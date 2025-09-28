from  app.rag.index import FlatL2Index, BM25Index
import uuid
import logging
from io import StringIO
from typing import List, Tuple, Dict, Any
from sentence_transformers import CrossEncoder
from pdfminer.high_level import extract_text_to_fp
from langchain_text_splitters import RecursiveCharacterTextSplitter
import threading
from dataclasses import dataclass
import re
import os


@dataclass
class SearchResult:
    text: str
    score: float


class KnowledgeBase:
    MODEL_CACHE_DIR = './model'
    DB_FOLDER = './data/db'
    VECTOR_FILE_PATH = f'{DB_FOLDER}/faiss.index'
    BM25_FILE_PATH = f'{DB_FOLDER}/bm25.pkl'
    CHUNK_FILE_PATH = f'{DB_FOLDER}/chunk.json'

    PAPER_FILE_PATH = './data/SC_RNA-seqanalysis_Tutorial.md'
    CHUNK_SIZE = 1000
    CHUNK_OVERLAP = 20

    def __init__(self, embed_model: str = 'all-MiniLM-L6-v2'):
        # 两种索引
        self.l2_index = FlatL2Index(embed_model, KnowledgeBase.MODEL_CACHE_DIR)
        self.bm25_index = BM25Index()
        self.cross_encoder = None

        # 文本内容
        self.chunks = None
        self.lock = threading.Lock()

        self.build_db()

    def enable_cross_encoder(self):
        self.cross_encoder = CrossEncoder(
            'sentence-transformers/distiluse-base-multilingual-cased-v2',
            cache_folder=KnowledgeBase.MODEL_CACHE_DIR,
        )

    def disable_cross_encoder(self):
        self.cross_encoder = None

    @staticmethod
    def chunk_paper():
        with open(KnowledgeBase.PAPER_FILE_PATH, 'r', encoding='utf-8') as f:
            text = f.read()

        sections = re.split(r'(?m)^#{1,6} ', text)                
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=KnowledgeBase.CHUNK_SIZE,
            chunk_overlap=KnowledgeBase.CHUNK_OVERLAP,
            separators=["\n\n", "\n", ".", ";",],
            keep_separator=False,
        )

        total_chunks = []
        for section in sections:
            chunks = splitter.split_text(section.strip())
            total_chunks.extend(chunks)

        return list(filter(lambda s: len(s)>100, total_chunks))

    def build_db(self):
        if os.path.exists(KnowledgeBase.DB_FOLDER):
            self.load()
        else:
            try:
                os.mkdir(KnowledgeBase.DB_FOLDER)
                chunks = KnowledgeBase.chunk_paper()
                self.l2_index.build(chunks)
                self.bm25_index.build(chunks)
                self.chunks = chunks
                self.save()
            except Exception as e:
                print(e)
                os.rmdir(KnowledgeBase.DB_FOLDER)

    def search(self, query: str, top_k: int = 5, alpha: float = 0.7) -> List[SearchResult]:
        """
        hybrid_merge
        """
        results_vec = self.l2_index.search(query, top_k=top_k)
        results_bm25 = self.bm25_index.search(query, top_k=top_k)
        results = KnowledgeBase._hybrid_merge_scores(results_vec, results_bm25, alpha)
        return self._pack_search_result(results)

    def search_vector(self, query: str, top_k: int = 5) -> List[SearchResult]:
        results = self.l2_index.search(query, top_k=top_k)
        return self._pack_search_result(results)
    
    def search_bm2(self, query: str, top_k: int = 5) -> List[SearchResult]:
        results = self.bm25_index.search(query, top_k=top_k)
        return self._pack_search_result(results)
    
    def rerank(self, query: str, results: List[SearchResult], top_k: int = 3) -> List[SearchResult]:
        if self.cross_encoder is None:
            return results
        # 构建 cross 模型输入 [(查询,选中的文档)]
        cross_inputs = [[query, result.text] for result in results]

        try:
            # 计算相关性得分
            scores = self.cross_encoder.predict(cross_inputs)
            # 重新赋值得分
            for score, result in zip(scores, results):
                result.score = float(score)
            # 按得分排序
            results = sorted(results, key=lambda x: x.score, reverse=True)
            # 返回前K个结果
            if top_k >= len(results):
                return results
            else:
                return results[:top_k]
        except Exception as e:
            logging.error(f"交叉编码器重排序失败: {str(e)}")
            return results
        
    def save(self):
        with self.lock:
            self.l2_index.save(KnowledgeBase.VECTOR_FILE_PATH)
            self.bm25_index.save(KnowledgeBase.BM25_FILE_PATH)
            import json
            with open(KnowledgeBase.CHUNK_FILE_PATH, 'w', encoding='utf-8') as f:
                json.dump(self.chunks, f, ensure_ascii=False, indent=2)

    def load(self):
        with self.lock:
            self.l2_index.load(KnowledgeBase.VECTOR_FILE_PATH)
            self.bm25_index.load(KnowledgeBase.BM25_FILE_PATH)
            import json
            with open(KnowledgeBase.CHUNK_FILE_PATH, 'r', encoding='utf-8') as f:
                self.chunks = json.load(f)
    
    def _pack_search_result(self, results: List[Tuple[float, int]]) -> List[SearchResult]:
        output = []
        for score, idx in results:
            chunk = self.chunks[idx]
            result = SearchResult(chunk, score)
            output.append(result)
        return output

    def _hybrid_merge_scores(
        list1: List[Tuple[float, int]], 
        list2: List[Tuple[float, int]], 
        alpha: float = 0.7
    ) -> List[Tuple[float, int]]:
        """
        Hybrid merge of two score lists, returning List[(score, idx)].
        """
        merged_dict = {}

        # --- list1 ---
        if list1:
            scores1 = [s for s, _ in list1]
            max1, min1 = max(scores1), min(scores1)
            for s, idx in list1:
                norm_s = (s - min1) / (max1 - min1 + 1e-8)
                merged_dict[idx] = alpha * norm_s

        # --- list2 ---
        if list2:
            scores2 = [s for s, _ in list2]
            max2, min2 = max(scores2), min(scores2)
            for s, idx in list2:
                norm_s = (s - min2) / (max2 - min2 + 1e-8)
                if idx in merged_dict:
                    merged_dict[idx] += (1 - alpha) * norm_s
                else:
                    merged_dict[idx] = (1 - alpha) * norm_s

        # --- sort and return (score, idx) ---
        merged_list = sorted(
            [(score, int(idx)) for idx, score in merged_dict.items()],
            key=lambda x: x[0],
            reverse=True
        )
        return merged_list


if __name__ == '__main__':
    db = KnowledgeBase()

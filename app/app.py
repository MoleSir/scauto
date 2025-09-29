import gradio as gr
from typing import List
import webbrowser
from app.config import config
from app.utils import init_logging, extract_json
from app.seurat import SeuratFlow
from app.llm import ChatLLM
import logging
import contextvars

ctx = contextvars.copy_context()

class SingleCellAnalysisApp:
    def __init__(self):
        init_logging()
        # 初始化 SeuratFlow 和 LLM
        self.sf = SeuratFlow.load_pbmc('pbmc_output')
        self.llm = ChatLLM(config.llm)

    def step_filter(self, history: list):
        logging.info("filter")
        prompt = self.sf.generate_quality_prompt()
        response = self.llm.chat(prompt)
        data = extract_json(response)
        nfeature_lower = data['nFeature_RNA']['lower']
        self.sf.filtering(nfeature_lower)

        # 累积对话
        history.append([prompt, response])
        return history

    def step_normalize(self, history: list):
        logging.info("normalize")
        prompt = self.sf.generate_normalization_prompt()
        response = self.llm.chat(prompt)
        data = extract_json(response)
        method = data['method']
        self.sf.normalize_data(method)
        self.sf.find_variable_features()
        self.sf.scale_data()
        self.sf.run_pca()

        history.append([prompt, response])
        return history

    def step_pca(self, history: list):
        logging.info("pca")
        prompt = self.sf.generate_pcs_prompt()
        response = self.llm.chat(prompt)
        data = extract_json(response)
        pcs = data['recommended_pcs']
        self.sf.find_neighbors(pcs)

        history.append([prompt, response])
        return history

    def step_cluster(self, history: list):
        logging.info("cluster")
        prompt = self.sf.generate_resolution_prompt()
        response = self.llm.chat(prompt)
        data = extract_json(response)
        resolution = data['resolution']
        self.sf.find_cluster(resolution)
        self.sf.umap()
        self.sf.dim_plot()
        self.sf.find_markers()

        history.append([prompt, response])
        return history

    def create_interface(self):
        logging.info('create_interface')
        with gr.Blocks() as demo:
            gr.Markdown("## Single-Cell Analysis AI Assistant")
            chat_display = gr.Chatbot([], elem_id="chatbot")

            with gr.Row():
                btn_filter = gr.Button("Run Filter")
                btn_normalize = gr.Button("Run Normalize")
                btn_pca = gr.Button("Run PCA")
                btn_cluster = gr.Button("Run Cluster")

            # 按钮绑定：把 chat_display 作为输入和输出
            btn_filter.click(
                fn=lambda history: ctx.run(self.step_filter, history),
                inputs=[chat_display],
                outputs=chat_display
            )
            btn_normalize.click(
                fn=lambda history: ctx.run(self.step_normalize, history),
                inputs=[chat_display],
                outputs=chat_display
            )
            btn_pca.click(
                fn=lambda history: ctx.run(self.step_pca, history),
                inputs=[chat_display],
                outputs=chat_display
            )
            btn_cluster.click(
                fn=lambda history: ctx.run(self.step_cluster, history),
                inputs=[chat_display],
                outputs=chat_display
            )
            
        return demo

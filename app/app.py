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
        self.sf = SeuratFlow.load_pbmc('pbmc_output')
        self.llm = ChatLLM(config.llm)

    def step_filter(self, history: list):
        logging.info("filter")
        prompt = self.sf.generate_quality_prompt()
        response = self.llm.chat(prompt)
        data = extract_json(response)
        nfeature_lower = data['nFeature_RNA']['lower']
        self.sf.filtering(nfeature_lower)

        history.append([prompt, response])
        # 隐藏当前按钮，显示下一个
        return history, gr.update(visible=False), gr.update(visible=True)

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
        return history, gr.update(visible=False), gr.update(visible=True)

    def step_pca(self, history: list):
        logging.info("pca")
        prompt = self.sf.generate_pcs_prompt()
        response = self.llm.chat(prompt)
        data = extract_json(response)
        pcs = data['recommended_pcs']
        self.sf.find_neighbors(pcs)

        history.append([prompt, response])
        return history, gr.update(visible=False), gr.update(visible=True)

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
        # 最后一步：只隐藏，不再显示新按钮
        return history, gr.update(visible=False)

    def create_interface(self):
        logging.info('create_interface')
        with gr.Blocks(css="#chatbot {height: 100%;}") as demo:
            gr.Markdown("## Single-Cell Analysis AI Assistant")

            with gr.Row():
                # Chatbot 占据更多空间
                chat_display = gr.Chatbot([], elem_id="chatbot", scale=8, min_height=600)

            with gr.Row():
                btn_filter = gr.Button("Run Filter", visible=True, scale=1)
                btn_normalize = gr.Button("Run Normalize", visible=False, scale=1)
                btn_pca = gr.Button("Run PCA", visible=False, scale=1)
                btn_cluster = gr.Button("Run Cluster", visible=False, scale=1)

            # filter -> normalize
            btn_filter.click(
                fn=lambda history: ctx.run(self.step_filter, history),
                inputs=[chat_display],
                outputs=[chat_display, btn_filter, btn_normalize]
            )
            # normalize -> pca
            btn_normalize.click(
                fn=lambda history: ctx.run(self.step_normalize, history),
                inputs=[chat_display],
                outputs=[chat_display, btn_normalize, btn_pca]
            )
            # pca -> cluster
            btn_pca.click(
                fn=lambda history: ctx.run(self.step_pca, history),
                inputs=[chat_display],
                outputs=[chat_display, btn_pca, btn_cluster]
            )
            # cluster -> end
            btn_cluster.click(
                fn=lambda history: ctx.run(self.step_cluster, history),
                inputs=[chat_display],
                outputs=[chat_display, btn_cluster]
            )

        return demo

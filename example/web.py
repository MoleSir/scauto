import gradio as gr

def on_click(history):
    # 改成往 chatbot 里加内容，而不是只 print
    history.append(["hi", "hihi"])
    return history

with gr.Blocks() as demo:
    chatbot = gr.Chatbot(label="实验对话")
    btn = gr.Button("点我")

    btn.click(fn=on_click, inputs=[chatbot], outputs=chatbot)

demo.launch()
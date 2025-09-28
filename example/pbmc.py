from app.seurat import SeuratFlow
from app.llm import ChatLLM
from app.utils import init_logging
import json
import re


init_logging()


def extract_json(response: str):
    match = re.search(r'(\{.*\})', response, re.DOTALL)
    if match is None:
        raise RuntimeError('no json in response!')
    json_str = match.group(1)
    data = json.loads(json_str)
    return data


def test_llm():
    sf = SeuratFlow.load_pbmc('pbmc_output')
    llm = ChatLLM()

    # Filter
    prompt = sf.generate_quality_prompt()
    response = llm.chat(prompt)
    data = extract_json(response)
    print(data['nFeature_RNA']['lower'])
    sf.filtering(data['nFeature_RNA']['lower'])

    # Normalize
    prompt = sf.generate_normalization_prompt()
    response = llm.chat(prompt)
    data = extract_json(response)
    print(data['method'])
    sf.normalize_data((data['method']))
    sf.find_variable_features()
    sf.scale_data()
    sf.run_pca()
    sf.elbow_plot()

    # Elbow
    prompt = sf.generate_pcs_prompt()
    response = llm.chat(prompt)
    data = extract_json(response)
    print(data['recommended_pcs'])
    sf.find_neighbors(data['recommended_pcs'])

    # Cluster
    prompt = sf.generate_resolution_prompt()
    response = llm.chat(prompt)
    data = extract_json(response)
    print(data['resolution'])
    sf.find_cluster(data['resolution'])

    sf.umap()
    sf.dim_plot()
    sf.find_markers()

    print('done')


def test():
    sf = SeuratFlow.load_pbmc('pbmc_output')

    sf.vln_plot()
    sf.filtering(30.0)
    sf.normalize_data('LogNormalize')
    sf.find_variable_features()
    sf.scale_data()
    sf.run_pca()
    sf.elbow_plot()
    sf.find_neighbors(10)
    sf.find_cluster(1)
    sf.umap()
    sf.dim_plot()
    sf.find_markers()


test_llm()
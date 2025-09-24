from rpy2 import robjects
from rpy2.rinterface_lib import callbacks
from typing import Literal, Optional
import logging
from app.config import config


# logging.basicConfig(filename="rpy2_r_output.log", level=logging.INFO)
# logger = logging.getLogger("R")


# def write_console(x):
#     logger.info(x.strip())


# callbacks.consolewrite_print = write_console
# callbacks.consolewrite_warnerror = write_console


class SeuratFlow:
    # SeuratObject
    SOBJ = 'seurat_obj'
    HVGS = 'hvgs'

    def __init__(self):
        # 获取 r 句柄
        self.r = robjects.r
        self.verbose = False
        self.sca = config.sca
        self.print('R.version.string')
        self.print('R.home()')

        # 导入必要的 package
        self.library('Seurat')
        self.library('ggplot2')
        self.library('dplyr')
        self.library('jsonlite')

    def init(self, output_path: str):
        self.output_path = output_path
        self.execute(f'dir.create("{output_path}", recursive = TRUE, showWarnings = FALSE)')
        self.execute(f'{SeuratFlow.SOBJ}[["percent.mt"]] <- PercentageFeatureSet({SeuratFlow.SOBJ}, pattern = "^MT-")')

    @staticmethod
    def load_pbmc(output_path: str):
        sf = SeuratFlow()
        sf.execute(f'{SeuratFlow.SOBJ} <- pbmc_small')
        sf.init(output_path)
        return sf
    
    @staticmethod
    def load_seurat_obj_by_10x( x10_path: str, output_path: str):
        """
            加载 Seurat Object
        """
        sf = SeuratFlow()
        sf.execute(f'{SeuratFlow.SOBJ} <- Read10X(data.dir = "{x10_path}")')
        sf.execute(f'{SeuratFlow.SOBJ} <- CreateSeuratObject(counts = {SeuratFlow.SOBJ}, project = "MyProject")')
        sf.init(output_path)
        return sf
    
    @staticmethod
    def load_seurat_obj_by_h5(h5_path: str, output_path: str):
        """
            加载 Seurat Object
        """
        sf = SeuratFlow()
        sf.execute(f'{SeuratFlow.SOBJ} <- Read10X_h5("{h5_path}")')
        sf.execute(f'{SeuratFlow.SOBJ} <- CreateSeuratObject(counts = {SeuratFlow.SOBJ}, project = "MyProject")') 
        sf.init(output_path)
        return sf
    
    ####################################################################################################
    #                               Single-Cell Analysis Flow
    ####################################################################################################

    def filtering(self, min_features: int):
        """
            过滤细胞
        """
        self.execute(
            f'{SeuratFlow.SOBJ} <- subset({SeuratFlow.SOBJ}, subset = nFeature_RNA > {min_features})'
        )
        # 记录参数
        self.filtering_min_features = min_features

    def normalize_data(self, method: Literal['LogNormalize', 'CLR', 'RC']):
        """
            对保留的 Cell 进行标准化
        """
        self.execute(
            f'{SeuratFlow.SOBJ} <- NormalizeData({SeuratFlow.SOBJ}, normalization.method = "{method}", scale.factor = {self.sca.normalize_scale})'
        )
        self.normalize_method = method

    def find_variable_features(self):
        """
            从所有基因中选出 最能反映细胞差异的基因（HVGs）
        """
        self.execute(f'n_hvgs <- min(2000, nrow({SeuratFlow.SOBJ}))')
        self.execute(f'{SeuratFlow.SOBJ} <- FindVariableFeatures({SeuratFlow.SOBJ}, selection.method = "vst", nfeatures = n_hvgs)')
        self.execute(f'{SeuratFlow.HVGS} <- VariableFeatures({SeuratFlow.SOBJ})')

    def scale_data(self):
        """
            对高变基因（HVGs）进行 z-score 标准化
        """
        self.execute(f'{SeuratFlow.SOBJ} <- ScaleData({SeuratFlow.SOBJ}, features = {SeuratFlow.HVGS}, verbose = {self._verbose()})')

    def run_pca(self):
        """
            对高变基因（HVGs）进行主成分分析
        """        
        self.execute(f'{SeuratFlow.SOBJ} <- RunPCA({SeuratFlow.SOBJ}, features = {SeuratFlow.HVGS}, npcs = {self.sca.pcs_count}, verbose = {self._verbose()})')

    def find_neighbors(self, dims_use: int):
        """
            为每个细胞找到最近的邻居 → 构建细胞图（graph）
        """
        self.execute(f'{SeuratFlow.SOBJ} <- FindNeighbors({SeuratFlow.SOBJ}, dims = 1:{dims_use}, verbose = {self._verbose()}, return.neighbor = TRUE)')
        self.pca_dims_use = dims_use

    def find_cluster(self, resolution: float):
        """
            基于邻近图进行 社区检测（graph-based clustering）
        """
        self.execute(f'{SeuratFlow.SOBJ} <- FindClusters({SeuratFlow.SOBJ}, resolution = {resolution}, verbose = {self._verbose()})')
        self.cluster_resolution = resolution

    def umap(self):
        self.execute(f'{SeuratFlow.SOBJ} <- RunUMAP({SeuratFlow.SOBJ}, dims = 1:{self.pca_dims_use}, verbose = {self._verbose()})')

    def find_markers(self):
        self.execute(f'markers <- FindAllMarkers({SeuratFlow.SOBJ}, only.pos = TRUE, min.pct = {self.sca.find_markers_min_pct}, logfc.threshold = {self.sca.find_markers_logfc_threshold})')

    ####################################################################################################
    #                               Infomation
    ####################################################################################################

    def num_cells(self) -> int:
        return self.r(f'ncol({SeuratFlow.SOBJ})')[0]
    
    def num_genes(self) -> int:
        return self.r(f'nrow({SeuratFlow.SOBJ})')[0]

    def high_veriable_genes(self) -> list[str]:
        return list(self.r[SeuratFlow.HVGS])

    def vln_plot(self, file_name: str='vln_plot.png', width: int=1000, height: int=800):
        self.execute(f'png(file.path("{self.output_path}", "{file_name}"), width = {width}, height = {height})')
        self.execute(f'print(VlnPlot({SeuratFlow.SOBJ}, features = c("nFeature_RNA", "nCount_RNA", "percent.mt"), ncol = 3))')
        self.execute('dev.off()')   

    def elbow_plot(self, file_name: str='elbow_plot.png', width: int=1000, height: int=800):
        self.execute(f'png(file.path("{self.output_path}", "{file_name}"), width = {width}, height = {height})')
        self.execute(f'print(ElbowPlot({SeuratFlow.SOBJ}, ndims = {self.sca.pcs_count}))')
        self.execute('dev.off()')       

    def dim_plot(self, file_name: str='umap_clusters.png', width: int=1000, height: int=800):
        self.execute(f'png(file.path("{self.output_path}", "{file_name}"), width = {width}, height = {height})')
        self.execute(f'print(DimPlot({SeuratFlow.SOBJ}, reduction = "umap", label = TRUE) + ggtitle("UMAP: clusters"))')
        self.execute('dev.off()')

    def _verbose(self) -> str:
        return "TRUE" if self.verbose else "FALSE"

    ####################################################################################################
    #                              prompt
    ####################################################################################################

    def generate_quality_prompt(
        self,
        percent_mt: Optional[str] = None,
        percent_ribo: Optional[str] = None,
        percent_hb: Optional[str] = None
    ) -> str:
        """
        根据 Seurat 对象信息生成用于 LLM 的质控提示（prompt）。
        """
        r = self.r
        SOBJ = self.SOBJ

        # 1. 获取可用的质量指标
        quality_metrics = []
        for metric in [percent_mt, percent_ribo, percent_hb]:
            if metric is not None:
                # 检查该列是否存在
                exists = r(f'"{metric}" %in% colnames({SOBJ}@meta.data)')[0]
                if exists:
                    quality_metrics.append(metric)

        quality_metrics_str = ", ".join(quality_metrics)

        # 2. 获取 nCount_RNA 和 nFeature_RNA 的 summary 和 quantile
        nCount_summary = r(f'summary({SOBJ}$nCount_RNA)')
        nCount_quantiles = r(f'quantile({SOBJ}$nCount_RNA, probs=c(0.05, 0.95))')
        
        nFeature_summary = r(f'summary({SOBJ}$nFeature_RNA)')
        nFeature_quantiles = r(f'quantile({SOBJ}$nFeature_RNA, probs=c(0.05, 0.95))')

        # 3. 构建 prompt
        prompt = f"""
I have summary statistics and quantile data for nCount_RNA, nFeature_RNA, {quality_metrics_str}, from a single cell experiment.
I want to determine refined cutoff values that are more sensitive to the tails of each distribution, by combining both the summary statistics and the quantile information. The goal is to filter out poor quality cells.

**nCount_RNA**
**Summary Statistics:**
* Minimum: {nCount_summary.rx2('Min.')[0]}
* 1st Quartile: {nCount_summary.rx2('1st Qu.')[0]}
* Median: {nCount_summary.rx2('Median')[0]}
* Maximum: {nCount_summary.rx2('Max.')[0]}

**Quantile Data:**
* 5th Percentile: {nCount_quantiles.rx2('5%')[0]}
* 95th Percentile: {nCount_quantiles.rx2('95%')[0]}

**nFeature_RNA**
**Summary Statistics:**
* Minimum: {nFeature_summary.rx2('Min.')[0]}
* 1st Quartile: {nFeature_summary.rx2('1st Qu.')[0]}
* Median: {nFeature_summary.rx2('Median')[0]}
* Maximum: {nFeature_summary.rx2('Max.')[0]}

**Quantile Data:**
* 5th Percentile: {nFeature_quantiles.rx2('5%')[0]}
* 95th Percentile: {nFeature_quantiles.rx2('95%')[0]}
"""

        # 4. 加入每个质量指标的 summary
        for metric in quality_metrics:
            prompt += f"\nSummary statistics for {metric}:\n"
            prompt += r(f"""
data_vector <- {SOBJ}@meta.data${metric}
nonzero_values <- data_vector[data_vector != 0]
summary_data <- summary(nonzero_values)
quantile_data <- quantile(data_vector, probs=0.95)
capture.output(summary_data)
""")[0]

        # 5. 总细胞数
        nCells = r(f'length({SOBJ}@meta.data$orig.ident)')[0]
        prompt += f"\n**Total number of cells:** {nCells}\n"

        # 新增英文 JSON 输出要求
        prompt += (
            "**Please provide the refined lower and upper cutoff values for nCount_RNA and nFeature_RNA"
            f"{', and the upper cutoff values for ' + quality_metrics_str if quality_metrics else ''}, "
            "calculated based on the provided data and taking into account the potential presence of tails in the distribution. "
            "Do not generate the cutoff ONLY based on the percentiles, instead combine the percentiles with a logic that removes outliers, "
            "but still keeps good data. Make sure to state that the researcher should test a range of values around your recommendation.**\n\n"
            "Start your response with your analysis and reasoning, and then at the very end provide the recommended cutoff values in strict JSON format, "
            "so that it can be directly parsed in Python. The JSON format should be as follows:\n"
            "{\n"
            '  "nCount_RNA": {"lower": <lower_value>, "upper": <upper_value>},\n'
            '  "nFeature_RNA": {"lower": <lower_value>, "upper": <upper_value>'
        )

        if quality_metrics:
            for m in quality_metrics:
                prompt += f', "{m}_upper": <upper_value>'
        prompt += '}\n}\n'

        prompt += (
            "\nPlease provide your analysis first, and ensure that the JSON block appears exactly as specified at the end."
        )

        return prompt

    def generate_normalization_prompt(self) -> str:
        """
        根据 Seurat 对象信息生成用于 LLM 的 normalization 推荐提示（prompt）。
        """
        r = self.r
        SOBJ = self.SOBJ

        # 1. 获取细胞数
        num_cells = r(f'ncol({SOBJ})')[0]

        # 2. 获取所有 count 值的均值和标准差
        gene_expr_mean = r(f'mean({SOBJ}@assays$RNA@counts@x)')[0]
        gene_expr_sd = r(f'sd({SOBJ}@assays$RNA@counts@x)')[0]

        # 3. library sizes 及 CV —— 直接在 R 中计算
        library_sizes_mean = r(f'mean(Matrix::colSums({SOBJ}@assays$RNA@counts))')[0]
        library_sizes_sd   = r(f'sd(Matrix::colSums({SOBJ}@assays$RNA@counts))')[0]
        library_size_cv = library_sizes_sd / library_sizes_mean if library_sizes_mean != 0 else 0

        # 4. 可选 normalization 方法
        seurat_normalization_methods = ["LogNormalize", "CLR", "RC"]
        methods_str = ", ".join(seurat_normalization_methods)

        # 5. 构建 prompt —— 要求输出解释 + JSON 方便解析
        prompt = (
            f"Consider the specific characteristics of the single-cell RNA-seq dataset, such as the number of cells, "
            f"the distribution of gene expression values, and the observed library size variations. "
            f"Recommend the most appropriate normalization method for this dataset from the following options available in Seurat: "
            f"{methods_str}. Explain why this method is preferred and discuss any potential alternatives.\n\n"
            f"The single-cell RNA-seq dataset contains {num_cells} cells. "
            f"The mean gene expression is {gene_expr_mean:.4f} with a standard deviation of {gene_expr_sd:.4f}. "
            f"The coefficient of variation for library sizes is {library_size_cv:.4f}.\n\n"
            "Please output your answer in two parts:\n"
            "1. A short explanation of your reasoning.\n"
            "2. A JSON block with only the method name, formatted exactly as follows:\n"
            "{\n"
            "  \"method\": \"<one of LogNormalize, CLR, RC>\"\n"
            "}\n"
            "Do not add any text after the JSON block."
        )

        return prompt

    def generate_pcs_prompt(self, experimental_design: str = None) -> str:
        """
        根据 Seurat 对象 PCA 结果生成用于 LLM 的主成分推荐 prompt。
        """
        r = self.r
        SOBJ = self.SOBJ

        # 1. 检查 PCA 是否已经运行
        pca_exists = r(f'!is.null({SOBJ}@reductions$pca)')[0]
        if not pca_exists:
            raise ValueError("Please run PCA on the Seurat object first (e.g., using RunPCA)")

        # 2. 获取每个 PC 的方差贡献百分比
        variance_explained = r(f'{SOBJ}@reductions$pca@stdev^2')
        total_variance = sum(variance_explained)
        variance_pct = [round((v / total_variance) * 100, 2) for v in variance_explained]
        variance_text = ", ".join([f"PC{i+1}: {v}%" for i, v in enumerate(variance_pct)])

        # 3. 构建 prompt
        if experimental_design:
            prompt_start = (
                f"I have a single-cell experiment where I performed principal component analysis (PCA) "
                f"on {experimental_design}. The variance explained by each PC is:\n\n"
            )
        else:
            prompt_start = (
                "I have a single-cell experiment where I performed principal component analysis (PCA). "
                "The variance explained by each PC is: "
            )

        prompt = (
            f"{prompt_start}{variance_text}\n\n"
            "Based on this information, determine the optimal number of PCs to use for downstream analysis, "
            "such as finding neighbors or running UMAP. Explain your reasoning and consider the following factors:\n\n"
            "* **Elbow point:** Is there a clear 'elbow' in the scree plot?\n"
            "* **Variance explained:** What percentage of the total variance is captured by the chosen number of PCs?\n"
            "* **Balance between complexity and interpretability:** A higher number of PCs might capture more subtle variation "
            "but make the analysis more complex.\n\n"
            "Return your final answer in the following strict JSON format:\n\n"
            "{\n"
            "  \"recommended_pcs\": <number>,\n"
            "  \"explanation\": \"<short explanation>\"\n"
            "}\n"
        )

        return prompt

    def generate_resolution_prompt(self, use_SCT: bool = False) -> str:
        """
        根据 Seurat 对象信息生成用于 LLM 的 clustering resolution 推荐 prompt。
        """
        r = self.r
        SOBJ = self.SOBJ

        # 1. 获取细胞数和基因数
        n_cells = r(f'ncol({SOBJ})')[0]
        n_genes = r(f'nrow({SOBJ})')[0]

        # 2. 计算平均基因表达方差（每个基因的表达量变异性）
        mean_expression_variability = r(
            f'mean(apply({SOBJ}@assays$RNA@counts, 1, var))'
        )[0]

        # 3. 获取邻居距离的中位数，先判断对象是否存在
        if use_SCT:
            neighbor_check = r(f'!is.null({SOBJ}@neighbors$SCT.nn) && !is.null({SOBJ}@neighbors$SCT.nn@nn.dist)')[0]
            print(neighbor_check)
            if not neighbor_check:
                raise ValueError(
                    "FindNeighbors must be run with return.neighbor = TRUE option for SCT. "
                    "Please rerun FindNeighbors with this option after SCTransform."
                )
            median_neighbor_distance = r(f'median({SOBJ}@neighbors$SCT.nn@nn.dist)')[0]
        else:
            neighbor_check = r(f'!is.null({SOBJ}@neighbors$RNA.nn) && !is.null({SOBJ}@neighbors$RNA.nn@nn.dist)')[0]
            if not neighbor_check:
                raise ValueError(
                    "FindNeighbors must be run with return.neighbor = TRUE option for RNA. "
                    "Please rerun FindNeighbors with this option."
                )
            median_neighbor_distance = r(f'median({SOBJ}@neighbors$RNA.nn@nn.dist)')[0]

        # 4. 构建 prompt
        prompt = (
            f"I am analyzing single-cell RNA sequencing data. My dataset consists of {n_cells} cells "
            f"and {n_genes} genes.\n"
            f"The mean expression variability across genes is {mean_expression_variability:.4f} "
            f"and the median neighbor distance in the k-nearest neighbor graph is {median_neighbor_distance:.4f}.\n\n"
            "What resolution would be most suitable for identifying distinct and subtle populations of cells in my data? "
            "Please recommend a resolution **between 0.2 and 2.0**. "
            "Provide the output as JSON in the following format: "
            '{"resolution": <number>, "Reasoning": "..."} '
            "Start your response saying that, based on the data characteristics, I recommend;"
        )

        return prompt

    ####################################################################################################
    #                               R lang
    ####################################################################################################

    def execute(self, source: str):
        self.r(source)

    def library(self, package: str):
        self.execute(f'library({package})')

    def print(self, obj: str):
        self.execute(f'print({obj})')

    def get(self, name: str):
        return self.r[name]
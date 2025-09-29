
import tomli
from dataclasses import dataclass


@dataclass
class LLMConfig:
    chat_model: str
    base_url: str
    api_key: str


@dataclass
class RAGConfig:
    embed_model: str
    cross_encoder: str
    chunk_size: int
    chunk_overlap: int


@dataclass
class SCAConfig:
    normalize_scale: float
    min_high_variable_count: int
    pcs_count: int
    find_markers_min_pct: float
    find_markers_logfc_threshold: float


@dataclass
class Config:
    llm: LLMConfig
    rag: RAGConfig
    sca: SCAConfig


config_path = "./config/config.toml"
with open(config_path, "rb") as f: 
    data = tomli.load(f)

config = Config(
    llm=LLMConfig(**data["llm"]),
    rag=RAGConfig(**data["rag"]),
    sca=SCAConfig(**data["sca"])
)


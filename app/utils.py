import logging
from rpy2.rinterface_lib import callbacks
import re
import json


def init_logging(log_level=logging.INFO, r_log_file: str = 'rpy2_r_output.log'):
    # 配置 Python 日志
    logging.basicConfig(
        level=log_level,
        format="[%(levelname)s] %(message)s",
        handlers=[logging.StreamHandler()]  # 只输出到终端
    )

    # 配置 R 输出日志
    r_logger = logging.getLogger("R")
    r_logger.setLevel(logging.INFO)
    r_logger.propagate = False  # 不向上级 logger 传递，不会打印到控制台

    r_file_handler = logging.FileHandler(r_log_file, mode="w", encoding="utf-8")
    r_file_handler.setFormatter(logging.Formatter("%(asctime)s - %(message)s"))
    r_logger.addHandler(r_file_handler)

    def write_console(x):
        r_logger.info(x.strip())

    callbacks.consolewrite_print = write_console
    callbacks.consolewrite_warnerror = write_console


def extract_json(response: str):
    match = re.search(r'(\{.*\})', response, re.DOTALL)
    if match is None:
        raise RuntimeError('no json in response!')
    json_str = match.group(1)
    data = json.loads(json_str)
    return data

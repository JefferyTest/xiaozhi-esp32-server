import os
import sys

# 添加项目根目录到Python路径
current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.abspath(os.path.join(current_dir, "..", ".."))
sys.path.insert(0, project_root)

from config.logger import setup_logging
import importlib

logger = setup_logging()


def create_instance(class_name, *args, **kwargs):
    # 创建LLM实例
    if os.path.exists(os.path.join('core', 'providers', 'llm', class_name, f'{class_name}.py')):
        lib_name = f'core.providers.llm.{class_name}.{class_name}'
        if lib_name not in sys.modules:
            sys.modules[lib_name] = importlib.import_module(f'{lib_name}')
        from core.utils import usage_stats
        from core.utils import llm_failover

        provider_class = sys.modules[lib_name].LLMProvider
        config = args[0] if args and isinstance(args[0], dict) else None
        tail_args = tuple(args[1:]) if config is not None else ()

        def build(cfg):
            """用同一套构造参数重建实例（用于切换模型），重建后照样挂用量统计。"""
            return usage_stats.instrument_llm(provider_class(cfg, *tail_args, **kwargs), class_name)

        model_key, model_names = llm_failover.inspect_models(config)
        if model_key and len(model_names) > 1:
            # 配置了多个模型名：按顺序故障转移，正常只用第一个
            first_config = dict(config)
            first_config[model_key] = model_names[0]
            logger.info(f"LLM 多模型故障转移已启用: {' -> '.join(model_names)}")
            return llm_failover.FailoverLLM(
                build(first_config), build, first_config, model_key, model_names
            )

        return usage_stats.instrument_llm(
            provider_class(*args, **kwargs), class_name
        )

    raise ValueError(f"不支持的LLM类型: {class_name}，请检查该配置的type是否设置正确")

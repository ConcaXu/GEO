"""
豆包（火山方舟 Seedream）文生图封装。
对外暴露 generate_image_with_doubao，与原 generate_image_with_tongyi 返回结构对齐：
    { "success": bool, "image_url": str, "task_id": str, "prompt": str, "error": str }
"""

from typing import Dict, Optional

DEFAULT_DOUBAO_IMAGE_MODEL = "doubao-seedream-5-0-260128"
DEFAULT_BASE_URL = "https://ark.cn-beijing.volces.com/api/v3"

# Seedream 5.0 要求最小像素总量
_MIN_PIXELS = 3_686_400

# 常见纵横比 → 满足最小像素要求的 2K 档尺寸
_RATIO_2K = [
    (16 / 9, "2560x1440"),   # 横向 16:9
    (9 / 16, "1440x2560"),   # 竖向 9:16
    (4 / 3, "2304x1728"),    # 横向 4:3
    (3 / 4, "1728x2304"),    # 竖向 3:4
    (3 / 2, "2496x1664"),    # 横向 3:2
    (2 / 3, "1664x2496"),    # 竖向 2:3
    (1.0, "2048x2048"),      # 方形 1:1
]


def _closest_2k_for_ratio(ratio: float) -> str:
    """按纵横比挑一个 ≥ _MIN_PIXELS 的标准 2K 尺寸。"""
    best = min(_RATIO_2K, key=lambda x: abs(x[0] - ratio))
    return best[1]


def _normalize_size(size):
    """
    把外部传进来的 size 归一化成 Seedream 接受的字符串（且满足最小像素要求）。
    - 关键字：1K → 自动按方形升到 2K 档；2K/4K 透传
    - 形如 "宽*高" / "宽x高"：保留比例，按比例映射到 ≥ _MIN_PIXELS 的 2K 档
    - 其它/空：回退到方形 2K
    """
    if not size:
        return _closest_2k_for_ratio(1.0)

    s = str(size).strip().upper().replace("×", "X").replace("*", "X")

    if s in {"1K"}:
        return _closest_2k_for_ratio(1.0)
    if s in {"2K", "4K"}:
        return s

    if "X" in s:
        parts = s.split("X")
        if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():
            w, h = int(parts[0]), int(parts[1])
            if w > 0 and h > 0:
                if w * h >= _MIN_PIXELS:
                    return f"{w}x{h}"
                return _closest_2k_for_ratio(w / h)

    return _closest_2k_for_ratio(1.0)


def generate_image_with_doubao(
    prompt: str,
    api_key: str,
    model: str = DEFAULT_DOUBAO_IMAGE_MODEL,
    size: str = "1K",
    base_url: str = DEFAULT_BASE_URL,
    watermark: bool = True,
) -> Dict:
    """
    调用豆包 Seedream 文生图。
    """
    if not prompt or not str(prompt).strip():
        return {"success": False, "error": "图片 prompt 为空", "prompt": prompt}
    if not api_key:
        return {"success": False, "error": "豆包图像 API Key 未配置", "prompt": prompt}

    try:
        from volcenginesdkarkruntime import Ark
    except ImportError as e:
        return {
            "success": False,
            "error": f"未安装方舟 SDK：pip install 'volcengine-python-sdk[ark]'。详情：{e}",
            "prompt": prompt,
        }

    norm_size = _normalize_size(size)

    try:
        client = Ark(base_url=base_url, api_key=api_key)
        resp = client.images.generate(
            model=model,
            prompt=prompt,
            sequential_image_generation="disabled",
            response_format="url",
            size=norm_size,
            stream=False,
            watermark=watermark,
        )
    except Exception as e:
        return {
            "success": False,
            "error": f"豆包文生图调用失败：{e}",
            "prompt": prompt,
        }

    try:
        data = getattr(resp, "data", None) or []
        if not data:
            return {
                "success": False,
                "error": "豆包返回 data 为空",
                "prompt": prompt,
                "response": str(resp),
            }
        first = data[0]
        image_url = getattr(first, "url", None) or (first.get("url") if isinstance(first, dict) else None)
        if not image_url:
            return {
                "success": False,
                "error": f"豆包返回缺少 url（size={norm_size}）",
                "prompt": prompt,
                "response": str(resp),
            }
        return {
            "success": True,
            "image_url": image_url,
            "task_id": getattr(resp, "id", "") or "",
            "prompt": prompt,
            "model": model,
            "size": norm_size,
        }
    except Exception as e:
        return {
            "success": False,
            "error": f"解析豆包返回失败：{e}",
            "prompt": prompt,
            "response": str(resp),
        }

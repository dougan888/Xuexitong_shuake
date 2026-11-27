# Copyright (c) 2025 Mortal004
# All rights reserved.
# This software is provided for non-commercial use only.
# For more information, see the LICENSE file in the root directory of this project.

import re
import time

from openai import OpenAI
from core.config_manager import ConfigManager
from core.no_proxy import create_direct_httpx_client
from task.tool import color


def _strip_think_tags(text: str) -> str:
    """移除推理模型（如 deepseek-r1）输出中的 <think>...</think> 思考链。"""
    if not text:
        return ''
    return re.sub(r'<think>.*?</think>', '', text, flags=re.DOTALL).strip()


def _resolve_ai_params(api_key, base_url, model, temperature, timeout):
    cfg = ConfigManager().get_ai_config()
    resolved_key = (api_key or cfg.get('api_key') or '').strip()
    resolved_url = (base_url or cfg.get('base_url') or 'https://api.deepseek.com').strip()
    resolved_model = (model or cfg.get('model') or 'deepseek-chat').strip()
    try:
        resolved_temp = float(temperature if temperature is not None else cfg.get('temperature', 0.7))
    except (TypeError, ValueError):
        resolved_temp = 0.7
    try:
        resolved_timeout = float(timeout if timeout is not None else cfg.get('timeout', 45.0))
    except (TypeError, ValueError):
        resolved_timeout = 45.0
    return resolved_key, resolved_url, resolved_model, resolved_temp, resolved_timeout


def test_ai_connection(api_key: str, base_url: str, model: str, timeout: float = 15.0) -> tuple[bool, str]:
    """测试自定义 OpenAI 兼容接口连通性。"""
    api_key = (api_key or '').strip()
    base_url = (base_url or '').strip()
    model = (model or '').strip()
    if not api_key:
        return False, '请先填写 API Key'
    if not base_url:
        return False, '请先填写 Base URL'
    if not model:
        return False, '请先填写 Model 名称'
    start = time.time()
    try:
        client = OpenAI(
            api_key=api_key,
            base_url=base_url,
            http_client=create_direct_httpx_client(float(timeout or 15.0)),
        )
        response = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": "请只回复OK"}],
            temperature=0.1,
            max_tokens=16,
            stream=False,
        )
        reply = _strip_think_tags(response.choices[0].message.content or '')
        elapsed_ms = int((time.time() - start) * 1000)
        return True, f'连接成功（{elapsed_ms}ms）| 回复：{reply[:40]}'
    except Exception as exc:
        return False, f'连接失败：{exc}'


def DeepSeekAsk(API_KEY, title, _type, base_url=None, model=None, temperature=None, timeout=None):

    if _type in ['单选题','判断题']:
        prompt=('不要其他话语，我仅需要这些题目的选择答案，返回的答案必须是列表格式，列表中的每个元素都是字符串,'
                '答案必须从给你的选项中选择，并且只能是其中一个答案，不能自己编造答案,'
                '最终你给出的答案格式应当类似于下面这样：["答案"]\n')
    elif _type=='多选题':
        prompt=('不要其他话语，我仅仅需要这些题目的选择答案哟，返回的答案必须是列表格式，列表中的每个元素都是字符串,'
                '答案必须从给你的选项中选择，可以选择多个答案，不能自己编造答案,'
                '最终你给出的答案格式应当类似于下面这样：["答案1","答案2",...]\n')
    elif _type in ['简答题','论述题']:
        prompt=('不要其他话语，我仅仅需要这些题目的选择答案哟，返回的答案必须是列表格式，列表中的每个元素都是字符串,'
                '只需给出文字答案即可,不要有多余的内容,答案要都在列表内，不要在列表后再加什么内容,'
                '最终你给出的答案格式应当类似于下面这样：["答案"]\n')
    elif _type=='填空题':
        prompt=('不要其他话语，我仅仅需要这些题目的选择答案哟，返回的答案必须是列表格式，列表中的每个元素都是字符串,'
                '只需给出文字答案即可,不要有多余的内容,答案要都在列表内，不要在列表后再加什么内容,有多少个空，列表中就要有多少个元素,'
                '最终你给出的答案格式应当类似于下面这样：["答案"]或["答案1","答案2",...]\n')
    else:
        prompt = '''请根据以下题目要求回答问题：
                                                  1.不要其他话语，我仅仅需要这些题目的选择答案哟

                            2.所有题目的答案必须从选项 A、B、C、D 中选择。多选题必须选多个答案，其答案紧挨着即可不用用'/'隔开

                            3.对于判断题，答案只能是 A 或 B，分别对应题目中的 A（对） 和 B（错）。

                            4.简答题只需给出文字答案即可,不要有多余的内容,论述题同样，论述题的答案字数在五十字左右,不要出现字母或题号数字

                            5.填空题的每个答案用“,”隔开

                            6.如果题目重复出现，只需回答一次，不要重复回答。

                            7.请严格按照题目编号顺序给出答案,1,2,3,4这样的题目序号顺序给出选择的答案。
                            每个题目的答案用“/”隔开,答案中不要题号，只需要答案，不用重复问题,不要给多了答案，有多少道题就给多少答案，
                            /的数量是能保持比题目数量少一个，不能多也不能少,不要有换行符

                            8.最终你给出的答案格式应当类似于下面这样：A/B,C,D/C/论述题答案/D/填空题答案1,填空题答案2,...

                            9.请你注意每道题目开头的【】里面内容判断这道题目是什么类型的题目
                                                    \n'''
    prompt += title

    api_key, resolved_url, resolved_model, resolved_temp, resolved_timeout = _resolve_ai_params(
        API_KEY, base_url, model, temperature, timeout
    )
    if api_key:
        message = {"role": "user", "content": prompt}
        client = OpenAI(
            api_key=api_key,
            base_url=resolved_url,
            http_client=create_direct_httpx_client(resolved_timeout),
        )
        response = client.chat.completions.create(
            model=resolved_model,
            messages=[message],
            temperature=resolved_temp,
            stream=False
        )
        answer = _strip_think_tags(response.choices[0].message.content or '')
    else:
        print(color.red('请输入正确的 API Key'), flush=True)
        return '[]'
    match = re.search(r'\[(.*?)\]', answer)
    if match:
        answer = match.group(0)
    print(answer, flush=True)
    return answer

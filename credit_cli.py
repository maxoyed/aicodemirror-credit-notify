import argparse
import re
import sys
import urllib.parse
from typing import Optional, Tuple

import requests
import os
import time
import hmac
import hashlib
import base64
from dotenv import load_dotenv

load_dotenv()


def login_and_fetch_dashboard(base_url: str, username: str, password: str, timeout: float = 20.0) -> str:
    """
    登录并抓取 /dashboard 页面 HTML。
    返回 dashboard HTML 字符串；抛出异常表示失败。
    """
    session = requests.Session()

    # 1) 获取 CSRF token
    r_csrf = session.get(f"{base_url}/api/auth/csrf", timeout=timeout)
    r_csrf.raise_for_status()
    csrf_token = r_csrf.json().get("csrfToken")
    if not csrf_token:
        raise RuntimeError("未获取到 csrfToken")

    # 2) 提交凭证登录
    headers = {
        "Content-Type": "application/x-www-form-urlencoded",
        "Origin": base_url,
        "Referer": f"{base_url}/login",
    }
    data = {
        "identifier": username,
        "password": password,
        "csrfToken": csrf_token,
        "callbackUrl": f"{base_url}/login",
    }
    encoded_data = urllib.parse.urlencode(data)

    r_login = session.post(
        f"{base_url}/api/auth/callback/credentials?",
        headers=headers,
        data=encoded_data,
        timeout=timeout,
        allow_redirects=True,
    )
    r_login.raise_for_status()

    # 3) 抓取仪表板
    r_dash = session.get(f"{base_url}/dashboard", timeout=timeout, allow_redirects=True)
    r_dash.raise_for_status()
    return r_dash.text


def extract_credits_from_html(html_content: str) -> Optional[Tuple[int, int]]:
    """
    从 HTML 中提取 (current, max) 两个积分值。
    返回 (current, max) 或 None。
    """
    if not html_content:
        return None

    patterns = [
        r"\bcurrent\b[\"']?\s*:\s*[\"']?(\d+)[\"']?[\s\S]*?\bmax\b[\"']?\s*:\s*[\"']?(\d+)[\"']?",
        r"\"current\"\s*:\s*\"(\d+)\"[\s\S]*?\"max\"\s*:\s*\"(\d+)\"",
    ]

    # 1) 直接匹配
    for p in patterns:
        m = re.search(p, html_content, re.S)
        if m:
            try:
                return int(m.group(1)), int(m.group(2))
            except Exception:
                pass

    # 2) 去转义再匹配
    cleaned = html_content.replace('\\"', '"')
    for p in patterns:
        m = re.search(p, cleaned, re.S)
        if m:
            try:
                return int(m.group(1)), int(m.group(2))
            except Exception:
                pass

    return None


def build_dingtalk_webhook_url() -> Optional[str]:
    """
    基于环境变量构建钉钉自定义机器人 webhook URL。
    支持纯 token（DINGTALK_WEBHOOK_TOKEN）或 token + HMAC 签名
    （DINGTALK_WEBHOOK_TOKEN + DINGTALK_SIGN_SECRET）。
    """
    token = os.getenv("DINGTALK_WEBHOOK_TOKEN")
    if not token:
        return None

    base_url = f"https://oapi.dingtalk.com/robot/send?access_token={token}"
    secret = os.getenv("DINGTALK_SIGN_SECRET")
    if secret:
        timestamp = str(int(time.time() * 1000))
        string_to_sign = f"{timestamp}\n{secret}"
        hmac_code = hmac.new(
            secret.encode("utf-8"),
            string_to_sign.encode("utf-8"),
            digestmod=hashlib.sha256,
        ).digest()
        sign = base64.b64encode(hmac_code).decode("utf-8")
        return f"{base_url}&timestamp={timestamp}&sign={urllib.parse.quote_plus(sign)}"

    return base_url


def send_dingtalk_text_message(content: str, timeout: float = 10.0) -> bool:
    """
    通过钉钉自定义机器人发送文本消息。返回是否发送成功。
    若未配置环境变量则返回 False。
    """
    url = build_dingtalk_webhook_url()
    if not url:
        return False

    headers = {"Content-Type": "application/json;charset=utf-8"}
    payload = {
        "msgtype": "text",
        "text": {"content": content},
    }
    try:
        resp = requests.post(url, headers=headers, json=payload, timeout=timeout)
        resp.raise_for_status()
        data = resp.json()
        return data.get("errcode") == 0
    except Exception:
        return False


def main() -> int:
    parser = argparse.ArgumentParser(description="登录AICodeMirror并输出当前积分和总积分")
    parser.add_argument("username", help="手机号或用户名")
    parser.add_argument("password", help="密码")
    parser.add_argument(
        "--base-url",
        default="https://www.aicodemirror.com",
        help="站点基地址，默认 https://www.aicodemirror.com",
    )

    args = parser.parse_args()

    try:
        html = login_and_fetch_dashboard(args.base_url, args.username, args.password)
    except Exception as e:
        print(f"登录或抓取失败：{e}")
        return 1

    result = extract_credits_from_html(html)
    if not result:
        print("未能提取到积分信息")
        return 2

    current, max_credits = result
    print(f"当前积分: {current}")
    print(f"总积分: {max_credits}")

    # 按阈值条件推送钉钉（默认未配置则总是推送以保持兼容）
    min_credit_env = os.getenv("MIN_CREDIT")
    should_push = True
    if min_credit_env is not None and min_credit_env.strip() != "":
        try:
            min_credit = int(min_credit_env)
            should_push = current <= min_credit
        except Exception:
            # 不可解析时，退化为总是推送
            should_push = True

    if should_push:
        summary = f"AICodeMirror 积分不足提醒\n当前积分: {current}\n总积分: {max_credits}"
        sent = send_dingtalk_text_message(summary)
        if not sent:
            print("钉钉推送未成功（可能未配置或请求失败）")
    return 0


if __name__ == "__main__":
    sys.exit(main())

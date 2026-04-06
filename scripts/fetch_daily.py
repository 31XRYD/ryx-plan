# -*- coding: utf-8 -*-
"""
RYX日月星计划 - 数据采集脚本 v2
数据源：新浪（指数实时+K线+行业）+ 东方财富（需翻墙时的备用）
核心功能稳定可用，无需翻墙
"""

import json
import re
import sys
import requests
from datetime import datetime
from pathlib import Path

DATA_DIR = Path(__file__).parent.parent / "data"
DATA_DIR.mkdir(exist_ok=True)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Referer": "https://finance.sina.com.cn"
}

INDICES = [
    {"name": "上证指数", "code": "sh000001"},
    {"name": "深证成指", "code": "sz399001"},
    {"name": "创业板指", "code": "sz399006"},
    {"name": "科创50", "code": "sh000688"},
]


def load_json(filename):
    filepath = DATA_DIR / filename
    if filepath.exists():
        with open(filepath, "r", encoding="utf-8") as f:
            return json.load(f)
    return []


def save_json(filename, data):
    filepath = DATA_DIR / filename
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def fetch_realtime():
    """新浪实时行情"""
    codes = ",".join(idx["code"] for idx in INDICES)
    url = f"https://hq.sinajs.cn/list={codes}"
    try:
        r = requests.get(url, headers=HEADERS, timeout=10)
        r.encoding = "gbk"
        results = []
        for idx in INDICES:
            pattern = f'var hq_str_{idx["code"]}="(.+?)"'
            m = re.search(pattern, r.text)
            if m:
                f = m.group(1).split(",")
                close = float(f[2]) if f[2] else 0
                open_p = float(f[1]) if f[1] else 0
                high = float(f[4]) if f[4] else 0
                low = float(f[5]) if f[5] else 0
                volume = float(f[8]) if f[8] else 0
                amount = float(f[9]) if f[9] else 0
                date_raw = f[30] if len(f) > 30 else ""
                change_pct = round((close - (float(f[2]) if f[2] else 0)) / (float(f[2]) if f[2] else 1) * 100, 2)
                # 新浪字段: 名字,今开,昨收,当前,最高,最低,买1,卖1,成交量,成交额...
                results.append({
                    "name": idx["name"],
                    "code": idx["code"],
                    "close": close,
                    "open": open_p,
                    "high": high,
                    "low": low,
                    "change_pct": change_pct,
                    "volume": volume,
                    "amount": amount,
                    "date": date_raw.replace("-", ""),
                })
        return results
    except Exception as e:
        print(f"  [ERROR] 实时行情: {e}")
        return []


def fetch_kline(code, days=120):
    """新浪日K线"""
    url = "https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/CN_MarketData.getKLineData"
    try:
        r = requests.get(url, params={
            "symbol": code, "scale": "240", "ma": "no", "datalen": str(days),
        }, headers=HEADERS, timeout=15)
        data = r.json()
        records = []
        prev_close = None
        for item in data:
            close = float(item["close"])
            change_pct = round((close - prev_close) / prev_close * 100, 2) if prev_close else 0
            records.append({
                "date": item["day"],
                "open": float(item["open"]),
                "close": close,
                "high": float(item["high"]),
                "low": float(item["low"]),
                "volume": int(item["volume"]),
                "change_pct": change_pct,
            })
            prev_close = close
        return records
    except Exception as e:
        print(f"  [ERROR] K线 {code}: {e}")
        return []


def fetch_industry_rank():
    """新浪行业板块涨跌"""
    try:
        url = "https://vip.stock.finance.sina.com.cn/q/view/newSinaHy.php"
        r = requests.get(url, headers=HEADERS, timeout=10)
        r.encoding = "gbk"
        # 解析JSON: {"new_xxx":"code,名称,股票数,平均股价,今日涨跌,今日涨跌幅%,成交额,总市值,领涨代码,领涨幅,领涨价,领涨名",...}
        match = re.search(r'\{(.+)\}', r.text, re.DOTALL)
        if not match:
            return None
        # 提取每个板块
        industries = []
        # 找到JSON对象
        text = r.text
        json_str = text[text.index("{"):text.rindex("}")+1]
        data = json.loads(json_str)
        for key, val in data.items():
            parts = val.split(",")
            if len(parts) >= 6:
                industries.append({
                    "name": parts[1],
                    "change_pct": round(float(parts[5]), 2),
                })
        industries.sort(key=lambda x: x["change_pct"], reverse=True)
        return industries[:31]  # 申万一级行业31个
    except Exception as e:
        print(f"  [ERROR] 行业排名: {e}")
        return None


def fetch_north_flow():
    """北向资金 - 尝试多个接口"""
    # 方法1: 东方财富API（可能被墙）
    try:
        url = "https://push2.eastmoney.com/api/qt/kamt.kline/get"
        params = {"fields1": "f1,f2,f3", "fields2": "f51,f52,f53,f54,f55,f56", "klt": "101", "lmt": "1"}
        r = requests.get(url, params=params, headers=HEADERS, timeout=10)
        data = r.json().get("data", {})
        klines = data.get("s2n", [])
        if klines:
            latest = klines[-1].split(",")
            return {
                "date": latest[0][:10],
                "north_net_inflow_yi": round(float(latest[1]), 2),
            }
    except:
        pass

    # 方法2: 新浪北向资金接口
    try:
        url = "https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/MoneyFlow.ssc_bsfx_zjlrqs?page=1&num=1&sort=opendate&asc=0&datefrom=&dateto="
        r = requests.get(url, headers=HEADERS, timeout=10)
        data = r.json()
        if data:
            d = data[0]
            return {
                "date": d.get("opendate", ""),
                "north_net_inflow_yi": round(float(d.get("netamount", 0)) / 1e8, 2),
            }
    except:
        pass

    return None


def fetch_margin():
    """融资融券 - 尝试多个接口"""
    try:
        # 尝试东方财富push2
        url = "https://push2.eastmoney.com/api/qt/kamt.rtmin/get"
        params = {"fields1": "f1,f2,f3", "fields2": "f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61"}
        r = requests.get(url, params=params, headers=HEADERS, timeout=10)
        data = r.json().get("data", {})
        rzye = data.get("rzye", "0")
        if rzye and rzye != "0":
            return {
                "date": datetime.now().strftime("%Y-%m-%d"),
                "rzye_yi": round(float(rzye.replace(",", "")) / 1e8, 2),
            }
    except:
        pass
    return None


def generate_summary(indices, turnover, north):
    parts = []
    up = sum(1 for i in indices if i.get("change_pct", 0) > 0)
    total = len(indices)
    if total == 0:
        return "数据获取中"
    if up >= 3:
        parts.append(f"大盘偏强，{up}/{total}指数收红")
    elif up == 0:
        parts.append(f"{total}大指数全线下跌")
    else:
        parts.append(f"指数分化，{up}/{total}指数收红")
    if turnover and turnover > 0:
        if turnover > 15000:
            parts.append(f"成交{turnover:.0f}亿·活跃")
        elif turnover < 8000:
            parts.append(f"成交{turnover:.0f}亿·缩量")
        else:
            parts.append(f"成交{turnover:.0f}亿")
    if north:
        nf = north.get("north_net_inflow_yi", 0)
        if nf > 50:
            parts.append(f"北向大幅流入{nf:.0f}亿")
        elif nf < -50:
            parts.append(f"北向大幅流出{abs(nf):.0f}亿")
        elif nf > 0:
            parts.append(f"北向净流入{nf:.0f}亿")
        else:
            parts.append(f"北向净流出{abs(nf):.0f}亿")
    return "；".join(parts)


def fetch_daily():
    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M')}] 每日数据抓取...")
    print("  实时行情...")
    indices = fetch_realtime()
    turnover = sum(i.get("amount", 0) for i in indices)
    turnover_yi = round(turnover / 1e8, 2) if turnover else 0
    print("  北向资金...")
    north = fetch_north_flow()
    print("  融资融券...")
    margin = fetch_margin()
    print("  行业排名...")
    industry = fetch_industry_rank()
    summary = generate_summary(indices, turnover_yi, north)
    today = indices[0]["date"] if indices else datetime.now().strftime("%Y%m%d")
    today_fmt = f"{today[:4]}-{today[4:6]}-{today[6:8]}" if len(today) == 8 else today
    record = {
        "date": today_fmt,
        "indices": indices,
        "turnover_yi": turnover_yi,
        "north": north,
        "margin": margin,
        "industry": industry,
        "summary": summary,
    }
    daily_data = load_json("daily.json")
    daily_data = [d for d in daily_data if d.get("date") != today_fmt]
    daily_data.append(record)
    daily_data.sort(key=lambda x: x.get("date", ""))
    save_json("daily.json", daily_data)
    print(f"  {summary}")
    print(f"  共 {len(daily_data)} 天")
    return record


def fetch_history(days=120):
    print(f"抓取历史 {days} 天K线数据...")
    daily_data = load_json("daily.json")
    existing_dates = set(d.get("date") for d in daily_data)
    all_klines = {}
    for idx in INDICES:
        print(f"  {idx['name']}...")
        klines = fetch_kline(idx["code"], days)
        if klines:
            all_klines[idx["name"]] = {k["date"]: k for k in klines}
            print(f"    {len(klines)} 条")
    if not all_klines:
        print("  无数据")
        return daily_data
    common_dates = sorted(set.intersection(*[set(d.keys()) for d in all_klines.values()]))
    new_count = 0
    for date_str in common_dates:
        if date_str in existing_dates:
            continue
        indices = []
        total_amount = 0
        for idx in INDICES:
            if date_str in all_klines.get(idx["name"], {}):
                k = all_klines[idx["name"]][date_str]
                indices.append({
                    "name": idx["name"],
                    "code": idx["code"],
                    "close": k["close"],
                    "open": k["open"],
                    "high": k["high"],
                    "low": k["low"],
                    "change_pct": k["change_pct"],
                    "volume": k["volume"],
                    "amount": 0,
                })
        if indices:
            up = sum(1 for i in indices if i.get("change_pct", 0) > 0)
            if up >= 3:
                s = f"大盘偏强，{up}/{len(indices)}指数收红"
            elif up == 0:
                s = f"{len(indices)}大指数全线下跌"
            else:
                s = f"指数分化，{up}/{len(indices)}指数收红"
            record = {
                "date": date_str,
                "indices": indices,
                "turnover_yi": 0,
                "north": None,
                "margin": None,
                "industry": None,
                "summary": s,
            }
            daily_data.append(record)
            new_count += 1
    daily_data.sort(key=lambda x: x.get("date", ""))
    save_json("daily.json", daily_data)
    print(f"  新增 {new_count} 天，共 {len(daily_data)} 天")
    return daily_data


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "history":
        days = int(sys.argv[2]) if len(sys.argv) > 2 else 120
        fetch_history(days)
    else:
        fetch_daily()

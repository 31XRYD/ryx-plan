import requests, json

# 测试腾讯行业板块接口
url = "https://qt.gtimg.cn/q=bk0427,bk0428,bk0429"
r = requests.get(url, headers={"User-Agent":"Mozilla/5.0"}, timeout=10)
r.encoding = "gbk"
print("=== 腾讯板块 ===")
print(r.text[:800])

# 测试新浪行业接口
url2 = "https://vip.stock.finance.sina.com.cn/q/view/newSinaHy.php"
r2 = requests.get(url2, headers={"Referer":"https://finance.sina.com.cn","User-Agent":"Mozilla/5.0"}, timeout=10)
r2.encoding = "gbk"
print("\n=== 新浪行业 ===")
print(r2.text[:1500])

"""Generate the Traditional Chinese (Taiwan) catalogs from the Simplified ones.

Authoring tool only; the application never imports OpenCC at runtime.
Rerun after editing any shared/locales/{zh,patterns,claims}.json file:

    python -m venv /tmp/occ && /tmp/occ/bin/pip install opencc-python-reimplemented
    /tmp/occ/bin/python 02_backend/scripts/generate_zh_tw_locales.py

Writes shared/locales/zh-TW.json, patterns.zh-TW.json, claims.zh-TW.json and
t2s.json (a Traditional-to-Simplified character map used for query matching).
"""
import json
import re
from pathlib import Path

from opencc import OpenCC

LOCALES = Path(__file__).resolve().parents[2] / 'shared/locales'
S2TW = OpenCC('s2twp')
TW2S = OpenCC('tw2s')
# Taiwan usage applied after OpenCC; order matters.
GLOSSARY = [('智慧體', '智慧代理'), ('智能體', '智慧代理'), ('構建', '建構'), ('工作流(?!程)', '工作流程'),
            ('質量', '品質'), ('數據', '資料'), ('默認', '預設'), ('優化', '最佳化'), ('運行', '執行'),
            ('模板', '範本'), ('調用', '呼叫'), ('登錄', '登入'), ('實現', '實作'), ('信息', '資訊'),
            ('訪問', '存取'), ('配置', '設定'), ('自定義', '自訂'), ('只讀', '唯讀'), ('影象', '影像'),
            ('賬戶', '帳戶'), ('返回', '傳回'), ('告警', '警示'), ('批准', '核准'), ('裕度', '餘裕'),
            ('產品匯入', '產品導入'), ('演示', '示範'), ('語義', '語意'), ('上下文', '脈絡'), ('跳轉', '跳至'), ('擴充套件', '擴充')]


def tw(text):
    text = S2TW.convert(text)
    for pattern, replacement in GLOSSARY:
        text = re.sub(pattern, replacement, text)
    # s2twp reads 通过 as "via" (透過); verdicts need "pass" (通過).
    text = re.sub(r'(不|條件|未|已|驗證|測試|檢查|校驗|建構|均|項)透過', r'\1通過', text)
    return '通過' if text == '透過' else text


def write(name, value):
    (LOCALES / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def main():
    catalog = json.loads((LOCALES / 'zh.json').read_text(encoding='utf-8'))
    write('zh-TW.json', {key: tw(value) for key, value in catalog.items()})
    for name in ('patterns', 'claims'):  # [source, target] pairs; only the Chinese target changes
        pairs = json.loads((LOCALES / f'{name}.json').read_text(encoding='utf-8'))
        write(f'{name}.zh-TW.json', [[source, tw(target)] for source, target in pairs])
    chars = {c for c in ''.join(json.load(open(LOCALES / 'zh-TW.json', encoding='utf-8')).values())
             if '㐀' <= c <= '鿿'}
    # Cover query vocabulary that never appears in the display catalogs.
    chars |= set(tw('热失控蔓延隔热屏障管理余量响应电池包电芯能量密度续航安全成本重量质量温度封装外壳泄压气体标准合规需求设计'
                    '物料测试验证临界不通过图像照片文档证据阿特拉斯猎户座织女星宝马证明适用适合可否能否是否排气包装架构布局'
                    '昨天历史上周一小时过去重启删除创建部署修改配置调度启动停止公告告警警告拓扑连接关系图无效已处理器健康'
                    '状态概述总结运行队列排队线程流文件'))
    write('t2s.json', {c: TW2S.convert(c) for c in sorted(chars) if TW2S.convert(c) != c})
    print('wrote zh-TW catalogs:', len(catalog), 'entries')


if __name__ == '__main__':
    main()

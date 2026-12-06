#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""星盘面试分析：排盘 + 分布/相位/庙旺 + PDP + 胜任力计算。

用法: python3 cast.py 2000-01-01
优先星籁（含度数，可判跨座）；失败自动回退星座屋（仅星座）。
"""
import sys, re, json, html, subprocess, tempfile, datetime, os

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
SIGNS = ['白羊', '金牛', '双子', '巨蟹', '狮子', '处女',
         '天秤', '天蝎', '射手', '摩羯', '水瓶', '双鱼']
ELEMENT = {'白羊': '火', '狮子': '火', '射手': '火',
           '金牛': '土', '处女': '土', '摩羯': '土',
           '双子': '风', '天秤': '风', '水瓶': '风',
           '巨蟹': '水', '天蝎': '水', '双鱼': '水'}
MODE = {'白羊': '基本', '巨蟹': '基本', '天秤': '基本', '摩羯': '基本',
        '金牛': '固定', '狮子': '固定', '天蝎': '固定', '水瓶': '固定',
        '双子': '变动', '处女': '变动', '射手': '变动', '双鱼': '变动'}
PLANETS = ['太阳', '月亮', '水星', '金星', '火星', '木星', '土星']
WEIGHTS = {'太阳': 2, '月亮': 2, '水星': 1, '金星': 1, '火星': 1, '木星': 1, '土星': 1}
SHORT = {'太阳': '日', '月亮': '月', '水星': '水', '金星': '金', '火星': '火', '木星': '木', '土星': '土'}
DIGNITY = {'太阳': {'庙': ['狮子'], '旺': ['白羊']},
           '月亮': {'庙': ['巨蟹'], '旺': ['金牛']},
           '水星': {'庙': ['双子', '处女'], '旺': ['处女']}}
IDX = {s: i for i, s in enumerate(SIGNS)}


def _curl(args):
    r = subprocess.run(['curl', '-sL', '-A', UA, '--max-time', '40'] + args,
                       capture_output=True, text=True)
    return r.stdout


def _textify(h):
    t = re.sub(r'<script.*?</script>', '', h, flags=re.S)
    t = re.sub(r'<style.*?</style>', '', t, flags=re.S)
    t = re.sub(r'<[^>]+>', ' ', t)
    t = html.unescape(t)
    return re.sub(r'\s+', ' ', t)


def cast_xinglai(y, m, d, h, mi):
    jar = tempfile.mktemp()
    try:
        page = _curl(['-c', jar, 'https://www.xinglai.com/natalchart/chart/'])
        toks = re.findall(r'name="__RequestVerificationToken"[^>]*value="([^"]+)"', page)
        if not toks:
            return None
        fields = [('__RequestVerificationToken', toks[0]), ('Name', 'T'), ('Sex', '女'),
                  ('Year', str(y)), ('Month', str(m)), ('Day', str(d)),
                  ('Hour', str(h)), ('Minute', str(mi)), ('Timezone', '8'),
                  ('Country', '中国'), ('Province', '北京'), ('District', '北京'),
                  ('City', '北京'), ('Latitude', '39.9042'), ('Longitude', '116.4074')]
        args = ['-b', jar, '-c', jar, '-e', 'https://www.xinglai.com/natalchart/chart/',
                'https://www.xinglai.com/natalchart/chart/']
        for k, v in fields:
            args += ['--data-urlencode', f'{k}={v}']
        out = _curl(args)
        return _parse_xinglai(out)
    finally:
        if os.path.exists(jar):
            os.unlink(jar)


def _parse_xinglai(h):
    t = _textify(h)
    signs = '|'.join(SIGNS)
    chart = {}
    for p in PLANETS:
        m = re.search(p + r'\s*(' + signs + r')座\s*(\d+)°\s*(\d+)′', t)
        chart[p] = (m.group(1), int(m.group(2)) + int(m.group(3)) / 60) if m else None
    return chart if any(chart.values()) else None


def cast_xzw(y, m, d, h, mi):
    """回退源：仅星座可靠，度数与时间不可信，不做跨座拆分。"""
    jar = tempfile.mktemp()
    try:
        _curl(['-c', jar, 'https://www.xzw.com/astrolabe/'])
        fields = [('nickName', 'T'), ('ldType', '0'),
                  ('date[]', str(y)), ('date[]', str(m)), ('date[]', str(d)),
                  ('time[]', str(h)), ('time[]', str(mi)),
                  ('place[]', '北京'), ('place[]', '北京'), ('showAM', '1'),
                  ('sm1', '1'), ('open', 'true'), ('longitude', '116.40'),
                  ('latitude', '39.90'), ('timeZone', '8')]
        args = ['-b', jar, '-c', jar, '-e', 'https://www.xzw.com/astrolabe/',
                'https://www.xzw.com/astrolabe/post.php']
        for k, v in fields:
            args += ['--data-urlencode', f'{k}={v}']
        out = _curl(args)
        t = _textify(out)
        signs = '|'.join(SIGNS)
        chart = {}
        for p in PLANETS:
            m = re.search(p + r'.{0,60}?(' + signs + r')座', t)
            chart[p] = (m.group(1), None) if m else None
        return chart if any(chart.values()) else None
    finally:
        if os.path.exists(jar):
            os.unlink(jar)


def distribute(chart0, chart24):
    wsign, cross = {}, {}
    for p in PLANETS:
        s0 = chart0[p][0] if chart0 and chart0[p] else None
        s1 = chart24[p][0] if chart24 and chart24[p] else None
        if s0 and s1 and s0 != s1:
            cross[p] = (s0, s1)
            wsign[s0] = wsign.get(s0, 0) + WEIGHTS[p] / 2
            wsign[s1] = wsign.get(s1, 0) + WEIGHTS[p] / 2
        elif s0:
            wsign[s0] = wsign.get(s0, 0) + WEIGHTS[p]
    elem = {'火': 0, '土': 0, '风': 0, '水': 0}
    mode = {'基本': 0, '固定': 0, '变动': 0}
    for s, w in wsign.items():
        elem[ELEMENT[s]] += w
        mode[MODE[s]] += w
    return wsign, cross, elem, mode


MODE_MISS = {
    '基本': '基本缺位：计划与规划不是主导优势，偏「走一步、调一步」。',
    '固定': '固定缺位：持续输出与长期坚守不是主导优势，更擅长短平快、快速切换。',
    '变动': '变动缺位：应变与创新不是主导优势，更擅长按既定路线稳定推进。',
}
ELEM_MISS = {
    '火': '主动出击与拉通推进不是主导优势，行动偏谨慎克制，冲劲更多靠外部目标驱动',
    '水': '共情与换位思考不是主导优势，沟通偏理性、就事论事',
    '土': '稳定与缜密逻辑不是主导优势，更偏灵活、凭感觉办事，长期纪律性靠外部约束',
    '风': '思维发散与沟通表达不是主导优势，思考偏务实落地，不爱绕弯',
}
MODE_DOM = {
    '变动': '变动明显偏多：创新意识强、应变灵活，喜欢变化与新鲜感；做刻板、重复、强流程的输出会相对弱，需注意收尾与坚持。',
    '固定': '固定明显偏多：输出稳定、能长期坚守，适合朝固定目标持续投入；环境突变时适应会偏慢。',
    '基本': '基本明显偏多：擅长计划、规划能力强，目标拆解和按步骤推进是舒适区。',
}
ELEM_DOM = {
    '火': '火象明显偏多：适合拉通、执行力强、主动出击，但耐心维持和细节打磨相对弱。',
    '水': '水象明显偏多：沟通与换位思考强，感受细腻，适合需要理解人的工作，但容易情绪内耗。',
    '土': '土象明显偏多：思维稳定、逻辑缜密、务实可靠，但灵活应变与创意相对弱。',
    '风': '风象明显偏多：思维跳跃、理解与学习能力强，擅长沟通表达，但落地与坚持相对弱。',
}


def distribution_line(elem, mode):
    total = sum(WEIGHTS.values())
    mm = [k for k, v in mode.items() if v / total < 0.10]
    if mm:
        return ' '.join(MODE_MISS[k] for k in mm)
    em = [k for k, v in elem.items() if v / total < 0.10]
    if em:
        names = '、'.join(f'{k}象' for k in em)
        return f'{names}缺位：' + '；'.join(ELEM_MISS[k] for k in em) + '。'
    md = [k for k, v in mode.items() if v / total > 0.50]
    if md:
        return MODE_DOM[md[0]]
    ed = [k for k, v in elem.items() if v / total > 0.50]
    if ed:
        return ELEM_DOM[ed[0]]
    return '整体比较全面：没有单一象或某一模式明显偏多，也没有明显缺位——适应面广，但也不会自动在某一项上特别突出，需要靠具体环境激发。'


def aspect_of(a, b):
    d = abs(IDX[a] - IDX[b])
    d = min(d, 12 - d)
    return {0: '合', 3: '刑', 4: '三合', 6: '冲'}.get(d)


def aspects(chart0, chart24, cross):
    out = []
    trio = ['太阳', '月亮', '水星']
    for i in range(len(trio)):
        for j in range(i + 1, len(trio)):
            p, q = trio[i], trio[j]
            sp = cross.get(p, (chart0[p][0], chart0[p][0])) if chart0[p] else None
            sq = cross.get(q, (chart0[q][0], chart0[q][0])) if chart0[q] else None
            if not sp or not sq:
                continue
            seen = set()
            for a in set(sp):
                for b in set(sq):
                    asp = aspect_of(a, b)
                    if asp and asp not in seen:
                        seen.add(asp)
                        out.append(f'{SHORT[p]}{asp}{SHORT[q]}（{a}×{b}）')
    return out


def dignity_notes(chart0, cross):
    notes = []
    for p in ['太阳', '月亮', '水星']:
        if not chart0[p]:
            continue
        signs = set(cross.get(p, (chart0[p][0],)))
        for kind, lst in DIGNITY[p].items():
            if signs & set(lst):
                notes.append(f'{SHORT[p]}星{kind}相（{"、".join(s for s in signs if s in lst)}）')
    return notes


PDP = [('老虎', '火'), ('孔雀', '风'), ('考拉', '水'), ('猫头鹰', '土')]


def level_text(score):
    s = score / 9.0
    if s >= 0.40:
        return '强', '█████'
    if s >= 0.25:
        return '较强', '████'
    if s >= 0.15:
        return '中', '███'
    return '偏弱', '██'


def pdp_profile(elem, chart0):
    scores = {name: elem[el] for name, el in PDP}
    top = max(scores.values())
    sun_el = ELEMENT[chart0['太阳'][0]] if chart0.get('太阳') else None
    main = None
    for name, el in PDP:
        if abs(scores[name] - top) < 1e-6:
            if el == sun_el:
                main = name
                break
    if main is None:
        main = max(scores, key=lambda k: scores[k])
    rest = sorted((k for k in scores if k != main), key=lambda k: -scores[k])
    secondary = rest[0]
    chameleon = (max(scores.values()) - min(scores.values())) < 1.0
    return scores, main, secondary, chameleon


def competency(elem, mode, chart0, cross):
    moon_signs = cross.get('月亮', (chart0['月亮'][0],)) if chart0.get('月亮') else ()
    moon_bonus = 1.0 if set(moon_signs) & {'金牛', '巨蟹'} else 0.0
    dims = [
        ('计划性', mode['基本'], '基本占比'),
        ('创新应变', mode['变动'], '变动占比'),
        ('成就导向', (elem['火'] + mode['基本']) / 2, '火象+基本'),
        ('主动性', elem['火'], '火象'),
        ('责任心/坚守', (mode['固定'] + elem['土']) / 2, '固定+土象'),
        ('情绪稳定', min(9.0, mode['固定'] + moon_bonus), '固定' + ('+月亮旺相' if moon_bonus else '')),
        ('沟通协调', elem['风'], '风象'),
        ('人际共情', elem['水'], '水象'),
        ('分析精确', elem['土'], '土象'),
    ]
    rows = []
    for name, score, basis in sorted(dims, key=lambda x: -x[1]):
        lv, bar = level_text(score)
        rows.append((name, lv, bar, basis))
    return rows


def main():
    if len(sys.argv) == 2:
        y, m, d = map(int, sys.argv[1].split('-'))
    elif len(sys.argv) == 4:
        y, m, d = map(int, sys.argv[1:4])
    else:
        print('用法: python3 cast.py 2000-01-01')
        sys.exit(1)

    src = '星籁'
    c0 = cast_xinglai(y, m, d, 0, 0)
    nd = datetime.date(y, m, d) + datetime.timedelta(days=1)
    c24 = cast_xinglai(nd.year, nd.month, nd.day, 0, 0)
    if not c0 or not c24:
        src = '星座屋(回退:仅星座)'
        c0 = cast_xzw(y, m, d, 0, 0) or c0
        c24 = c0

    if not c0:
        print('两个源都失败了，稍后重试或改用 /tmp/xl_cast.sh 手动排盘。')
        sys.exit(2)

    wsign, cross, elem, mode = distribute(c0, c24)
    line = distribution_line(elem, mode)
    asp = aspects(c0, c24, cross)
    dig = dignity_notes(c0, cross)
    scores, pdp_main, pdp_second, chameleon = pdp_profile(elem, c0)
    comp = competency(elem, mode, c0, cross)

    print(f'== 排盘来源: {src}  {y}-{m:02d}-{d:02d} (0:00 / 24:00) ==')
    for p in PLANETS:
        a = c0[p][0] if c0[p] else '?'
        b = c24[p][0] if c24[p] else '?'
        mark = ' ↔ ' if p in cross else ' '
        print(f'{SHORT[p]}  {a}{mark}{b if p in cross else ""}')
    print('\n-- 加权落座（9份） --')
    for s, w in sorted(wsign.items(), key=lambda x: -x[1]):
        print(f'{s}: {w:g}')
    print('\n-- 四象 / 模式 --')
    print('四象:', {k: v for k, v in elem.items()}, ' 模式:', mode)
    print('\n-- 分布结论 --')
    print(line)
    print('\n-- 日/月/水 相位与庙旺 --')
    print('相位:', '、'.join(asp) if asp else '无主要相位')
    print('庙旺:', '、'.join(dig) if dig else '无')
    print('\n-- PDP --')
    for name, el in PDP:
        lv, bar = level_text(scores[name])
        print(f'{name}({el}): {scores[name]:g} {lv} {bar}')
    print(f'主型: {pdp_main}  次型: {pdp_second}  ' + ('判定变色龙' if chameleon else '非变色龙'))
    print('\n-- 胜任力 --')
    for name, lv, bar, basis in comp:
        print(f'{name}: {lv} {bar}  ({basis})')

    data = {
        'source': src, 'date': f'{y}-{m:02d}-{d:02d}',
        'signs_0': {p: (c0[p][0] if c0[p] else None) for p in PLANETS},
        'signs_24': {p: (c24[p][0] if c24[p] else None) for p in PLANETS},
        'cross': {p: list(v) for p, v in cross.items()},
        'weighted_signs': wsign, 'elements': elem, 'modes': mode,
        'distribution': line, 'aspects': asp, 'dignity': dig,
        'pdp': {'main': pdp_main, 'secondary': pdp_second,
                'chameleon': chameleon, 'scores': scores},
        'competency': [{'dim': n, 'level': lv, 'basis': bs} for n, lv, _, bs in comp],
    }
    print('\n-- JSON --')
    print(json.dumps(data, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()

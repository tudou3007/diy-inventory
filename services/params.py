"""
Complete JLCPCB classification-based parameter definitions
"""
import re, json

def normalize_value(val_str):
    if not val_str: return None, None
    val_str = str(val_str).strip().replace(' ', '').replace('±', '').replace('%', '').upper()
    m = re.match(r'([\d.]+)([A-Za-z\u03bc\u00b5\u03a9]+)?', val_str)
    if not m:
        try: return float(val_str), ''
        except ValueError: return None, None
    num = float(m.group(1))
    unit = (m.group(2) or '').replace('\u03bc', 'u').replace('\u00b5', 'u')
    UNIT = {'PF': 1e-12, 'NF': 1e-9, 'UF': 1e-6, 'MF': 1e-3, 'F': 1,
            'M\u03a9': 1e6, 'K\u03a9': 1e3, '\u03a9': 1, 'MOHM': 1e6, 'KOHM': 1e3, 'OHM': 1, 'R': 1,
            'MV': 1e-3, 'V': 1, 'KV': 1e3,
            'MA': 1e-3, 'A': 1,
            'MW': 1e-3, 'W': 1,
            'UH': 1e-6, 'NH': 1e-9, 'MH': 1e-3, 'H': 1,
            'MM': 1e-3, 'CM': 1e-2, 'M': 1,
            'HZ': 1, 'KHZ': 1e3, 'MHZ': 1e6}
    for k, v in sorted(UNIT.items(), key=lambda x: -len(x[0])):
        if unit.startswith(k): return num * v, k
        if unit.endswith(k):
            base = unit[:len(unit)-len(k)]
            if not base or base.isdigit(): return num * v, k
    try: return float(num), unit
    except ValueError: return None, None

def params_match(params_json, filters):
    try: params = json.loads(params_json) if params_json else {}
    except: params = {}
    for key, cond in filters.items():
        val = params.get(key, '')
        if not val: return False
        txt = cond.get('text', '')
        mn = cond.get('min', ''); mx = cond.get('max', '')
        if txt and txt.lower() not in val.lower(): return False
        if mn or mx:
            nv, _ = normalize_value(val)
            if nv is None: continue
            if mn:
                nm, _ = normalize_value(str(mn))
                if nm and nv < nm: return False
            if mx:
                nm, _ = normalize_value(str(mx))
                if nm and nv > nm: return False
    return True

def search_by_params(components, request_args):
    filters = {}
    for key in request_args:
        if key.startswith('p_'):
            rest = key[2:]
            if rest.endswith('_min'):
                pk = rest[:-4]
                filters.setdefault(pk, {})['min'] = request_args[key]
            elif rest.endswith('_max'):
                pk = rest[:-4]
                filters.setdefault(pk, {})['max'] = request_args[key]
            elif rest.endswith('_text'):
                pk = rest[:-5]
                filters.setdefault(pk, {})['text'] = request_args[key]
            else:
                filters.setdefault(rest, {})['text'] = request_args[key]
    if not filters: return components
    return [c for c in components if params_match(c.get('parameters', ''), filters)]

def get_subcategories(category):
    cats = {
        "电容": ["贴片多层陶瓷电容 (MLCC)","插件铝电解电容","贴片铝电解电容","贴片钽电容","薄膜电容 (CBB/CL)","安规电容 (X/Y 电容)","云母电容","可调电容"],
        "电阻": ["贴片厚膜通用电阻","贴片精密薄膜电阻","贴片采样毫欧电阻","插件碳膜电阻","插件金属膜电阻","绕线大功率水泥电阻","可调电位器","贴片排阻"],
        "电感/线圈/变压器": ["贴片叠层高频电感","贴片一体成型功率电感","插件绕线工字电感","贴片磁珠","共模滤波电感","环形磁环电感"],
        "二极管": ["通用整流二极管","肖特基二极管","超快恢复二极管","稳压齐纳二极管","TVS 瞬态抑制二极管","发光 LED 二极管","光电二极管","整流桥堆"],
        "三极管/MOS管/晶体管": ["NPN/PNP 信号三极管 (BJT)","N 沟道 MOSFET","P 沟道 MOSFET","双向可控硅","IGBT 功率管"],
        "集成电路 IC": ["线性 LDO 稳压 IC","DC-DC 升降压电源 IC","运算放大器","通用逻辑数字 IC (74/CD4000)","单片机 MCU","存储芯片 (EEPROM/FLASH)","电机驱动 IC","通信接口 IC (RS485/USB/CAN)"],
        "晶振谐振器": ["无源贴片晶振","有源晶振振荡器","32.768K 时钟晶振","陶瓷谐振器"],
        "连接器": ["板对板连接器","线对板端子座 (XH/PH/VH)","USB/Type-C 接口座","排针排母","射频 SMA/IPEX 天线座"],
        "按键/开关": ["电磁信号继电器","固态 SSR 继电器","轻触按键开关","有源 / 无源蜂鸣器","散热直流风扇","旋转编码器"],
        "传感器": ["NTC 热敏电阻","数字温度传感器 (DS18B20)","霍尔电流 / 位置传感器","红外发射接收对管","六轴加速度陀螺仪 IMU"],
        "电源管理": ["线性 LDO 稳压 IC","DC-DC 升降压电源 IC"],
        "电机驱动芯片": ["栅极驱动 IC","电机驱动 IC"],
    }
    return cats.get(category, [])

# Parameter type mapping
NU_TYPE = {'容值','电感量','阻抗值','标称阻值','阻值','单路阻值','稳压值','标称频率','输出频率',
           '击穿电压','反向耐压','耐压 Vceo','耐压 Vds','耐压','集电极耐压','输入耐压'}
VO_TYPE = {'额定电压','工作电压','供电电压','反向耐压','正向压降','线圈电压','控制电压','输入电压范围'}
CU_TYPE = {'额定电流','输出电流','导通电流 Id','正向电流','最大集电极电流','峰值驱动电流','负载电流','工作电流','饱和电流'}
PO_TYPE = {'额定功率'}
RE_TYPE = {'导通电阻 Rds (on)','直流电阻'}

def _param_type(key):
    if key in NU_TYPE: return 'numeric', ''
    if key in VO_TYPE: return 'numeric', 'V'
    if key in CU_TYPE: return 'numeric', 'A'
    if key in PO_TYPE: return 'numeric', 'W'
    if key in RE_TYPE: return 'numeric', '\u03a9'
    return 'text', ''

CAT_PARAMS = {}
def _add(cat, sub, params):
    if cat not in CAT_PARAMS: CAT_PARAMS[cat] = {}
    CAT_PARAMS[cat][sub] = [{'key': k, 'type': _param_type(k)[0], 'unit': _param_type(k)[1]} for k in params]

_add("电容","贴片多层陶瓷电容 (MLCC)",["品牌","封装规格","容值","精度","额定电压","温度系数"])
_add("电容","插件铝电解电容",["品牌","封装尺寸","容值","精度","额定电压","温度范围"])
_add("电容","贴片铝电解电容",["品牌","封装规格","容值","精度","额定电压"])
_add("电容","贴片钽电容",["品牌","封装规格","容值","精度","额定电压","温度系数"])
_add("电容","薄膜电容 (CBB/CL)",["品牌","封装尺寸","容值","精度","额定电压"])
_add("电容","安规电容 (X/Y 电容)",["品牌","封装规格","容值","额定电压"])
_add("电容","云母电容",["品牌","封装","容值","精度","额定电压","温度系数"])
_add("电容","可调电容",["品牌","封装","容量调节范围","额定电压"])
_add("电阻","贴片厚膜通用电阻",["品牌","封装规格","阻值","精度","额定功率","温度系数"])
_add("电阻","贴片精密薄膜电阻",["品牌","封装规格","阻值","精度","额定功率"])
_add("电阻","贴片采样毫欧电阻",["品牌","封装规格","阻值","精度","额定功率"])
_add("电阻","插件碳膜电阻",["品牌","封装尺寸","阻值","精度","额定功率","温度系数"])
_add("电阻","插件金属膜电阻",["品牌","封装尺寸","阻值","精度","额定功率","温度系数"])
_add("电阻","绕线大功率水泥电阻",["品牌","封装尺寸","阻值","精度","额定功率"])
_add("电阻","可调电位器",["品牌","封装规格","标称阻值","额定功率"])
_add("电阻","贴片排阻",["品牌","封装引脚数","单路阻值","精度","额定功率"])
_add("电感/线圈/变压器","贴片叠层高频电感",["品牌","封装规格","电感量","精度","额定电流","自谐振频率"])
_add("电感/线圈/变压器","贴片一体成型功率电感",["品牌","封装规格","电感量","饱和电流","直流电阻"])
_add("电感/线圈/变压器","插件绕线工字电感",["品牌","磁芯尺寸","电感量","额定电流","直流电阻"])
_add("电感/线圈/变压器","贴片磁珠",["品牌","封装规格","阻抗值","测试频率","额定电流","直流电阻"])
_add("电感/线圈/变压器","共模滤波电感",["品牌","封装规格","电感量","额定电流"])
_add("电感/线圈/变压器","环形磁环电感",["品牌","磁环尺寸","电感量","额定电流"])
_add("二极管","肖特基二极管",["品牌","封装","正向电流","反向耐压","正向压降"])
_add("二极管","通用整流二极管",["品牌","封装","正向电流","反向耐压"])
_add("二极管","超快恢复二极管",["品牌","封装","正向电流","反向耐压","反向恢复时间"])
_add("二极管","稳压齐纳二极管",["品牌","封装","稳压值","额定功率"])
_add("二极管","TVS 瞬态抑制二极管",["品牌","封装","击穿电压","峰值脉冲功率"])
_add("二极管","发光 LED 二极管",["品牌","封装","发光波长 / 颜色","工作电流","正向电压"])
_add("二极管","光电二极管",["品牌","封装","响应波长","反向耐压"])
_add("二极管","整流桥堆",["品牌","封装","整流电流","反向耐压"])
_add("三极管/MOS管/晶体管","NPN/PNP 信号三极管 (BJT)",["品牌","封装","耐压 Vceo","最大集电极电流","放大倍数 hFE"])
_add("三极管/MOS管/晶体管","N 沟道 MOSFET",["品牌","封装","耐压 Vds","导通电流 Id","导通电阻 Rds (on)"])
_add("三极管/MOS管/晶体管","P 沟道 MOSFET",["品牌","封装","耐压 Vds","导通电流 Id","导通电阻 Rds (on)"])
_add("三极管/MOS管/晶体管","IGBT 功率管",["品牌","封装","集电极耐压","额定电流","饱和压降"])
_add("连接器","板对板连接器",["品牌","封装","引脚数","间距","额定电流","耐压"])
_add("连接器","线对板端子座 (XH/PH/VH)",["品牌","封装","引脚数","端子间距","额定电流"])
_add("连接器","USB/Type-C 接口座",["品牌","封装","接口类型","触点数量","额定电流"])
_add("连接器","排针排母",["品牌","封装","引脚数量","间距","高度"])
_add("连接器","射频 SMA/IPEX 天线座",["品牌","封装","阻抗","工作频率"])
_add("按键/开关","轻触按键开关",["品牌","封装","按键行程","操作力度","额定电流"])
_add("按键/开关","旋转编码器",["品牌","封装","每转脉冲数","工作电压"])
_add("按键/开关","电磁信号继电器",["品牌","封装","线圈电压","触点电流","触点耐压"])
_add("按键/开关","固态 SSR 继电器",["品牌","封装","控制电压","负载电流","负载耐压"])
_add("电机驱动芯片","电机驱动 IC",["品牌","封装","驱动相数","峰值驱动电流","耐压"])
_add("电机驱动芯片","栅极驱动 IC",["品牌","封装","峰值驱动电流","耐压"])
_add("电源管理","DC-DC 升降压电源 IC",["品牌","封装","输入电压范围","输出电流","开关频率"])
_add("电源管理","线性 LDO 稳压 IC",["品牌","封装","输出电压","输出电流","输入耐压","精度"])
_add("传感器","NTC 热敏电阻",["品牌","封装","25\u2103阻值","B 值系数","测温范围"])
_add("传感器","数字温度传感器 (DS18B20)",["品牌","封装","测温范围","供电电压","通信协议","精度"])
_add("传感器","霍尔电流 / 位置传感器",["品牌","封装","检测量程","供电电压","输出类型"])
_add("传感器","六轴加速度陀螺仪 IMU",["品牌","封装","量程","供电电压","通信接口"])

def get_params(category, subcategory):
    return CAT_PARAMS.get(category, {}).get(subcategory, [])

def get_all_subcategories():
    result = []
    for cat_data in CAT_PARAMS.values():
        result.extend(cat_data.keys())
    return result

def get_filterable_categories():
    return list(CAT_PARAMS.keys())

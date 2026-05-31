from http.server import BaseHTTPRequestHandler
import time
import math
import random
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from api._lib.db import query
from api._lib.auth import get_user_from_request, require_write
from api._lib.response import json_response, error_response, options_response, get_query_params, get_body
from api._lib.simulator import strip_force, DEFAULT_SAMPLES


def crc16_modbus(data):
    crc = 0xFFFF
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return crc & 0xFFFF


def frame_hex(data_bytes):
    crc = crc16_modbus(data_bytes)
    full = data_bytes + bytes([crc & 0xFF, (crc >> 8) & 0xFF])
    return ' '.join(f'{b:02X}' for b in full)


# ── 直线位移补口剥离系统设备 (论文 4.3 / 4.6, RS-485 Modbus RTU) ──
DEVICES = [
    {
        'id': 1, 'name': '伺服电动缸', 'name_en': 'Servo Electric Cylinder',
        'slave_addr': 0x01, 'type': 'actuator', 'fc': 0x03,
        'desc': '单杆伺服电动缸，驱动剥离夹具沿补口轴向直线进给 (1–100 mm/min)',
        'registers': [
            {'addr': 40001, 'off': 0, 'name': '控制模式', 'unit': '',       'rw': 'RW', 'info': '0=手动 1=自动',          'vtype': 'enum'},
            {'addr': 40002, 'off': 1, 'name': '伺服使能', 'unit': '',       'rw': 'RW', 'info': '0=禁用 1=使能',          'vtype': 'bool'},
            {'addr': 40003, 'off': 2, 'name': '运行方向', 'unit': '',       'rw': 'RW', 'info': '0=剥离 1=回退',          'vtype': 'enum'},
            {'addr': 40004, 'off': 3, 'name': '速度设定', 'unit': 'mm/min', 'rw': 'RW', 'info': '剥离速度 1~100',         'vtype': 'u16'},
            {'addr': 40005, 'off': 4, 'name': '当前速度', 'unit': 'mm/min', 'rw': 'RO', 'info': '实际进给速度反馈',       'vtype': 'u16'},
            {'addr': 40006, 'off': 5, 'name': '当前位移', 'unit': 'mm',     'rw': 'RO', 'info': '剥离位移(×0.1)',         'vtype': 'u16', 'scale': 0.1},
            {'addr': 40007, 'off': 6, 'name': '推力反馈', 'unit': 'N',      'rw': 'RO', 'info': '电缸推力(×0.1)',         'vtype': 'u16', 'scale': 0.1},
            {'addr': 40008, 'off': 7, 'name': '状态字',   'unit': '',       'rw': 'RO', 'info': 'B0=运行 B1=故障 B2=到位', 'vtype': 'hex'},
            {'addr': 40009, 'off': 8, 'name': '故障代码', 'unit': '',       'rw': 'RO', 'info': '0=正常',                 'vtype': 'u16'},
        ]
    },
    {
        'id': 2, 'name': 'S型力传感采集', 'name_en': 'S-type Force DAQ',
        'slave_addr': 0x02, 'type': 'daq', 'fc': 0x04,
        'desc': '多通道 S 型拉压力传感器采集模块，量程 0–1000 N，综合精度优于 ±0.1%FS',
        'registers': [
            *[{'addr': 30001 + i, 'off': i, 'name': f'CH{i+1}力值', 'unit': 'N', 'rw': 'RO',
               'info': f'条带{i+1}剥离力(×0.1)', 'vtype': 'u16', 'scale': 0.1} for i in range(30)],
            {'addr': 30031, 'off': 30, 'name': '平均力值', 'unit': 'N',  'rw': 'RO', 'info': '全通道平均(×0.1)',  'vtype': 'u16', 'scale': 0.1},
            {'addr': 30032, 'off': 31, 'name': '峰值力值', 'unit': 'N',  'rw': 'RO', 'info': '全通道峰值(×0.1)',  'vtype': 'u16', 'scale': 0.1},
            {'addr': 30033, 'off': 32, 'name': '采样频率', 'unit': 'Hz', 'rw': 'RO', 'info': '当前采样率',        'vtype': 'u16'},
            {'addr': 30034, 'off': 33, 'name': '设备状态', 'unit': '',   'rw': 'RO', 'info': 'B0=采集中 B1=故障', 'vtype': 'hex'},
            {'addr': 30035, 'off': 34, 'name': '校准状态', 'unit': '',   'rw': 'RO', 'info': '0=未校准 1=已校准', 'vtype': 'enum'},
        ]
    },
    {
        'id': 3, 'name': '直线位置传感器', 'name_en': 'Linear Position Sensor',
        'slave_addr': 0x03, 'type': 'encoder', 'fc': 0x04,
        'desc': '高精度磁栅直线位移传感器，反馈剥离进给位置，分辨率 0.01 mm',
        'registers': [
            {'addr': 30001, 'off': 0, 'name': '当前位移', 'unit': 'mm',     'rw': 'RO', 'info': '绝对位移(×0.01)', 'vtype': 'u16', 'scale': 0.01},
            {'addr': 30002, 'off': 1, 'name': '进给速度', 'unit': 'mm/min', 'rw': 'RO', 'info': '当前速度',        'vtype': 'u16'},
            {'addr': 30003, 'off': 2, 'name': '行程余量', 'unit': 'mm',     'rw': 'RO', 'info': '剩余行程(×0.1)',  'vtype': 'u16', 'scale': 0.1},
            {'addr': 30004, 'off': 3, 'name': '设备状态', 'unit': '',       'rw': 'RO', 'info': 'B0=就绪 B1=故障', 'vtype': 'hex'},
            {'addr': 30005, 'off': 4, 'name': '内部温度', 'unit': '°C',     'rw': 'RO', 'info': '传感器温度(×0.1)', 'vtype': 'u16', 'scale': 0.1},
        ]
    },
    {
        'id': 4, 'name': '急停安全回路', 'name_en': 'E-Stop Safety Loop',
        'slave_addr': 0x04, 'type': 'safety', 'fc': 0x02,
        'desc': '安全继电器急停回路，监测急停按钮/限位/安全门，触发即切断伺服动力',
        'registers': [
            {'addr': 10001, 'off': 0, 'name': '急停按钮', 'unit': '', 'rw': 'RO', 'info': '0=正常 1=拍下', 'vtype': 'bool'},
            {'addr': 10002, 'off': 1, 'name': '前限位',   'unit': '', 'rw': 'RO', 'info': '0=未触发 1=触发', 'vtype': 'bool'},
            {'addr': 10003, 'off': 2, 'name': '后限位',   'unit': '', 'rw': 'RO', 'info': '0=未触发 1=触发', 'vtype': 'bool'},
            {'addr': 10004, 'off': 3, 'name': '安全门',   'unit': '', 'rw': 'RO', 'info': '0=关闭 1=打开', 'vtype': 'bool'},
            {'addr': 10005, 'off': 4, 'name': '回路状态', 'unit': '', 'rw': 'RO', 'info': '1=安全 0=已断开', 'vtype': 'bool'},
        ]
    },
]


def _get_test_state():
    try:
        return query(
            "SELECT * FROM tests WHERE status IN ('running','paused') ORDER BY created_at DESC LIMIT 1",
            fetchone=True
        )
    except Exception:
        return None


def _sim_values(dev_id, ts):
    running = bool(ts and ts.get('sim_running'))
    max_travel = float(ts.get('max_travel') or 2800) if ts else 2800
    pos = float(ts.get('current_position') or 0) if ts else 0
    speed = float(ts.get('peel_speed') or 10) if ts else 0
    seed = int(ts.get('sim_seed') or 1) if ts else 1
    strip_count = int(ts.get('strip_count') or 30) if ts else 30
    step = max_travel / DEFAULT_SAMPLES
    idx = int(round(pos / step)) if step > 0 else 0
    rnd = random.Random(int(time.time() * 5) + dev_id)

    if dev_id == 1:  # 伺服电动缸
        spd = int(speed) if running else 0
        thrust = 0
        if running:
            thrust = int(sum(strip_force(seed, s, idx, DEFAULT_SAMPLES) for s in range(1, strip_count + 1)) * 10)
        return [1 if running else 0, 1 if running else 0, 0, spd,
                max(0, spd + rnd.randint(-1, 1)) if running else 0,
                int(pos * 10) & 0xFFFF, thrust & 0xFFFF,
                0x0001 if running else 0x0004, 0]
    elif dev_id == 2:  # S型力采集
        forces = []
        for s in range(1, 31):
            f = strip_force(seed, s, idx, DEFAULT_SAMPLES) if running and s <= strip_count else 0
            forces.append(int(f * 10))
        avg_f = sum(forces) // 30 if running else 0
        max_f = max(forces) if running else 0
        return forces + [avg_f, max_f, int(float(ts.get('sample_rate') or 10)) if running else 0,
                         0x0001 if running else 0x0000, 1]
    elif dev_id == 3:  # 直线位置传感器
        return [int(pos * 100) & 0xFFFF if running else int(pos * 100) & 0xFFFF,
                int(speed) if running else 0,
                int(max(0, max_travel - pos) * 10) & 0xFFFF,
                0x0001, 250 + rnd.randint(-5, 5)]
    elif dev_id == 4:  # 急停回路
        return [0, 0, 0, 0, 1]
    return []


def _format_reg(reg, raw):
    scale = reg.get('scale', 1)
    if reg['vtype'] == 'hex':
        return f'0x{raw:04X}'
    if scale != 1:
        decimals = max(0, -int(math.floor(math.log10(scale)))) if scale > 0 else 1
        return f'{raw * scale:.{decimals}f}'
    return str(raw)


def _build_reg_data(dev, ts):
    values = _sim_values(dev['id'], ts)
    result = []
    for j, reg in enumerate(dev['registers']):
        raw = values[j] if j < len(values) else 0
        result.append({**reg, 'raw': raw, 'display': _format_reg(reg, raw)})
    return result, values


def _make_frames(slave, fc, start, count, vals=None):
    req = bytes([slave, fc, (start >> 8) & 0xFF, start & 0xFF, (count >> 8) & 0xFF, count & 0xFF])
    bc = count * 2
    resp = bytes([slave, fc, bc])
    for v in (vals or [0] * count)[:count]:
        resp += bytes([(v >> 8) & 0xFF, v & 0xFF])
    return frame_hex(req), frame_hex(resp)


def _gen_comm_log(ts, count=15):
    now = time.time()
    entries = []
    for i in range(count):
        ct = now - (count - 1 - i) * 0.2
        stamp = time.strftime('%H:%M:%S', time.localtime(ct)) + f'.{int((ct % 1) * 1000):03d}'
        for dev in DEVICES:
            vals = _sim_values(dev['id'], ts)
            rc = len(dev['registers'])
            req_h, resp_h = _make_frames(dev['slave_addr'], dev['fc'], 0, rc, vals)
            fc_names = {0x02: 'ReadDiscreteInputs(02)', 0x03: 'ReadHoldingRegs(03)', 0x04: 'ReadInputRegs(04)'}
            r0, r1 = dev['registers'][0]['addr'], dev['registers'][-1]['addr']
            entries.append({
                'time': stamp, 'device': dev['name'], 'addr': f"{dev['slave_addr']:02d}",
                'tx': req_h, 'rx': resp_h, 'fc': f"FC{dev['fc']:02d}",
                'fc_name': fc_names.get(dev['fc'], ''),
                'decoded': f"读取 {dev['name']}(站号{dev['slave_addr']:02d}) 寄存器{r0}~{r1} ({rc}个)",
                'latency': random.randint(2, 10), 'ok': True,
            })
    return entries[-(count * 4):]


WRITE_CMDS = {
    'enable': (1, 1, '使能'), 'disable': (1, 0, '禁用'),
    'start': (1, 1, '启动'), 'stop': (1, 0, '停止'),
    'reset_fault': (8, 0, '故障复位'),
}


class handler(BaseHTTPRequestHandler):
    def do_OPTIONS(self):
        options_response(self)

    def do_GET(self):
        try:
            params = get_query_params(self)
            action = params.get('action', 'status')
            ts = _get_test_state()
            running = bool(ts and ts.get('sim_running'))

            if action == 'status':
                devs = []
                for dev in DEVICES:
                    regs, _ = _build_reg_data(dev, ts)
                    devs.append({
                        'id': dev['id'], 'name': dev['name'], 'name_en': dev['name_en'],
                        'slave_addr': dev['slave_addr'], 'type': dev['type'],
                        'fc': f"FC{dev['fc']:02d}", 'desc': dev['desc'], 'online': True,
                        'latency': random.randint(2, 10), 'err_cnt': 0,
                        'ok_cnt': random.randint(8000, 50000), 'registers': regs,
                    })
                json_response(self, {
                    'devices': devs, 'is_running': running,
                    'comm': {'port': 'COM3', 'baud': 115200, 'data_bits': 8, 'stop_bits': 1,
                             'parity': 'None', 'protocol': 'Modbus RTU', 'interface': 'RS-485',
                             'timeout': 500},
                })
            elif action == 'comm_log':
                n = min(int(params.get('count', '15')), 50)
                json_response(self, {'entries': _gen_comm_log(ts, n), 'is_running': running})
            elif action == 'registers':
                did = int(params.get('device_id', '1'))
                dev = next((d for d in DEVICES if d['id'] == did), None)
                if not dev:
                    return error_response(self, '设备不存在', 404)
                regs, vals = _build_reg_data(dev, ts)
                req_h, resp_h = _make_frames(dev['slave_addr'], dev['fc'], 0, len(regs), vals)
                json_response(self, {
                    'device': {'id': dev['id'], 'name': dev['name'],
                               'slave_addr': dev['slave_addr'], 'fc': f"FC{dev['fc']:02d}"},
                    'registers': regs, 'frame': {'tx': req_h, 'rx': resp_h},
                })
            else:
                error_response(self, f'未知操作: {action}')
        except Exception as e:
            error_response(self, str(e), 500)

    def do_POST(self):
        try:
            payload = get_user_from_request(self.headers)
            body = get_body(self)
            action = body.get('action', '')

            if action == 'scan_devices':
                results = [{'addr': d['slave_addr'], 'name': d['name'], 'online': True,
                            'latency': random.randint(2, 12)} for d in DEVICES]
                json_response(self, {'message': f'扫描完成，{len(DEVICES)} 台设备全部在线', 'results': results})
                return

            # 写寄存器/快捷控制属于写操作
            if not require_write(self, payload):
                return

            if action == 'write_register':
                did = int(body.get('device_id', 0))
                raddr = int(body.get('register_addr', 0))
                val = int(body.get('value', 0))
                dev = next((d for d in DEVICES if d['id'] == did), None)
                if not dev:
                    return error_response(self, '设备不存在', 404)
                reg = next((r for r in dev['registers'] if r['addr'] == raddr), None)
                if not reg:
                    return error_response(self, f'寄存器 {raddr} 不存在')
                if reg['rw'] == 'RO':
                    return error_response(self, f'寄存器 {raddr}({reg["name"]}) 为只读')
                req_h = frame_hex(bytes([dev['slave_addr'], 0x06, (reg['off'] >> 8) & 0xFF,
                                         reg['off'] & 0xFF, (val >> 8) & 0xFF, val & 0xFF]))
                json_response(self, {
                    'message': f'写入成功: {dev["name"]} {reg["name"]}={val}',
                    'frame': {'tx': req_h, 'rx': req_h, 'fc': 'FC06',
                              'decoded': f"写入 {dev['name']}(站号{dev['slave_addr']:02d}) "
                                         f"寄存器{raddr}({reg['name']}) = {val}"},
                })
            elif action == 'quick_control':
                did = int(body.get('device_id', 0))
                cmd = body.get('command', '')
                dev = next((d for d in DEVICES if d['id'] == did), None)
                if not dev:
                    return error_response(self, '设备不存在', 404)
                if cmd not in WRITE_CMDS:
                    return error_response(self, f'未知命令: {cmd}')
                off, val, label = WRITE_CMDS[cmd]
                req_h = frame_hex(bytes([dev['slave_addr'], 0x06, 0, off, (val >> 8) & 0xFF, val & 0xFF]))
                json_response(self, {
                    'message': f'{dev["name"]} {label}命令已发送',
                    'frame': {'tx': req_h, 'rx': req_h, 'fc': 'FC06',
                              'decoded': f"{dev['name']}(站号{dev['slave_addr']:02d}) {label}"},
                })
            else:
                error_response(self, f'未知操作: {action}')
        except Exception as e:
            error_response(self, str(e), 500)

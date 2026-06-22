"""
Flask 后端 API 服务器
=====================
支持本地运行和云端部署（Render / Railway）。
"""
import sys
import os
from pathlib import Path

ROOT_DIR = Path(__file__).parent
sys.path.insert(0, str(ROOT_DIR))

from flask import Flask, jsonify, send_from_directory, request
from flask_cors import CORS

from data_pipeline import get_connection, get_latest_status, build_hourly_aggregation
from config import DATA_DIR, LOCAL_KB_PATH

# 可选导入：AI 模型不存在时自动降级
try:
    from ai_models.prophet_model import ResourceForecaster
    PROPHET_AVAILABLE = True
except Exception:
    PROPHET_AVAILABLE = False

try:
    from ai_models.rag_engine import RAGEngine
    RAG_AVAILABLE = True
except Exception:
    RAG_AVAILABLE = False

from ai_models.local_kb import LocalKnowledgeBase

import random
import numpy as np
from datetime import datetime, timedelta

app = Flask(__name__, static_folder='server_static', static_url_path='')
CORS(app)


# ==================== 静态页面 ====================

@app.route('/')
def index():
    return send_from_directory(app.static_folder, 'index.html')


# ==================== API: 总览 ====================

@app.route('/api/overview')
def api_overview():
    try:
        conn = get_connection()
        df = get_latest_status(conn)
        conn.close()
        if df is not None and not df.empty:
            return jsonify({'success': True, 'data': df.to_dict(orient='records')})
    except Exception:
        pass
    # 演示数据
    demo = [
        {'floor': '1F', 'area': '自习区', 'occupancy_rate': 0.75, 'available': 50, 'total_seats': 200, 'occupied': 150},
        {'floor': '2F', 'area': '自习区', 'occupancy_rate': 0.82, 'available': 36, 'total_seats': 200, 'occupied': 164},
        {'floor': '3F', 'area': '阅览区', 'occupancy_rate': 0.65, 'available': 70, 'total_seats': 200, 'occupied': 130},
        {'floor': '4F', 'area': '静音区', 'occupancy_rate': 0.45, 'available': 88, 'total_seats': 160, 'occupied': 72},
    ]
    return jsonify({'success': True, 'data': demo, 'demo': True})


# ==================== API: 趋势 ====================

@app.route('/api/trend')
def api_trend():
    try:
        conn = get_connection()
        df = build_hourly_aggregation(conn)
        conn.close()
        if not df.empty:
            return jsonify({'success': True, 'data': df.to_dict(orient='records')})
    except Exception:
        pass
    demo = []
    for day in range(7):
        for hour in range(8, 22):
            base = 0.3 + 0.4 * (1 - abs(hour - 13) / 8)
            rate = min(0.95, base + random.uniform(-0.1, 0.1))
            demo.append({'date': f'2026-06-{15 + day:02d}', 'hour': hour, 'avg_rate': round(rate, 4)})
    return jsonify({'success': True, 'data': demo, 'demo': True})


# ==================== API: 预测 ====================

@app.route('/api/predict')
def api_predict():
    if PROPHET_AVAILABLE:
        try:
            conn = get_connection()
            forecast, summary = ResourceForecaster.train_and_predict(conn=conn, periods=168)
            conn.close()
            if forecast is not None:
                fc = forecast[['ds', 'yhat', 'yhat_lower', 'yhat_upper']].tail(168)
                return jsonify({
                    'success': True,
                    'forecast': {
                        'ds': fc['ds'].astype(str).tolist(),
                        'yhat': fc['yhat'].round(2).tolist(),
                        'yhat_lower': fc['yhat_lower'].round(2).tolist(),
                        'yhat_upper': fc['yhat_upper'].round(2).tolist(),
                    },
                    'summary': summary,
                })
        except Exception:
            pass
    # 模拟预测
    now = datetime.now()
    fc = {'ds': [], 'yhat': [], 'yhat_lower': [], 'yhat_upper': []}
    for i in range(168):
        t = now + timedelta(hours=i)
        base = 45 + 15 * np.sin(i / 12 * np.pi)
        noise = np.random.normal(0, 5)
        y = base + noise
        fc['ds'].append(t.strftime('%Y-%m-%d %H:%M'))
        fc['yhat'].append(round(y, 1))
        fc['yhat_lower'].append(round(y - 10, 1))
        fc['yhat_upper'].append(round(y + 10, 1))
    return jsonify({
        'success': True,
        'forecast': fc,
        'summary': {
            'avg_forecast': 0.55,
            'peak_time': '06月25日 14:00',
            'peak_rate': 0.78,
            'low_time': '06月26日 06:00',
            'low_rate': 0.28,
            'period': 7,
        },
        'demo': True,
    })


# ==================== API: 问答 ====================

@app.route('/api/qa')
def api_qa():
    q = request.args.get('q', '')
    if not q:
        return jsonify({'success': False, 'error': '请输入问题'})
    try:
        kb = LocalKnowledgeBase()
        answer = kb.match(q)
        if answer:
            return jsonify({'success': True, 'answer': answer, 'source': 'local_kb', 'cost': 0})
        if RAG_AVAILABLE:
            engine = RAGEngine()
            result = engine.answer(q)
            return jsonify({'success': True, 'answer': result['answer'], 'source': result['source'], 'cost': result.get('cost', 0)})
        return jsonify({'success': True, 'answer': f'已收到你的问题：「{q}」。该问题暂未收录到本地词库，请联系管理员添加。', 'source': 'fallback', 'cost': 0})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


# ==================== API: 常见问题 ====================

@app.route('/api/faq')
def api_faq():
    try:
        kb = LocalKnowledgeBase()
        faq = kb.export_for_frontend()
        return jsonify({'success': True, 'data': faq})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


# ==================== API: 健康检查 ====================

@app.route('/api/health')
def api_health():
    return jsonify({
        'status': 'ok',
        'version': '1.0.0',
        'prophet': PROPHET_AVAILABLE,
        'rag': RAG_AVAILABLE,
    })


# ==================== 启动 ====================

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    print(f"\n  LZU Campus Resource Platform")
    print(f"  Open: http://localhost:{port}")
    print(f"  Ctrl+C to stop\n")
    app.run(host='0.0.0.0', port=port, debug=False)

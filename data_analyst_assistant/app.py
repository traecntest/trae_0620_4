"""
自然语言驱动的数据分析智能助手系统
主应用入口 - Flask API服务
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS

from config.settings import config
from services.dialog_service import dialog_service


def create_app():
    app = Flask(__name__, static_folder='frontend/static', static_url_path='/static')
    app.config['SECRET_KEY'] = config.SECRET_KEY

    CORS(app)

    @app.route('/')
    def index():
        return send_from_directory('frontend', 'index.html')

    @app.route('/api/chat', methods=['POST'])
    def chat():
        data = request.get_json()
        query = data.get('query', '')
        session_id = data.get('session_id')

        if not query:
            return jsonify({
                'success': False,
                'error': '请输入查询内容'
            }), 400

        result = dialog_service.process_query(query, session_id)

        return jsonify(result)

    @app.route('/api/session/<session_id>', methods=['GET'])
    def get_session(session_id):
        session = dialog_service.get_session(session_id)
        if session:
            return jsonify({
                'success': True,
                'session': session
            })
        return jsonify({
            'success': False,
            'error': '会话不存在'
        }), 404

    @app.route('/api/session/<session_id>', methods=['DELETE'])
    def clear_session(session_id):
        dialog_service.clear_session(session_id)
        return jsonify({
            'success': True,
            'message': '会话已清除'
        })

    @app.route('/api/history/<session_id>', methods=['GET'])
    def get_history(session_id):
        history = dialog_service.get_history(session_id)
        return jsonify({
            'success': True,
            'history': history
        })

    @app.route('/api/metadata', methods=['GET'])
    def get_metadata():
        metadata = dialog_service.get_metadata_info()
        return jsonify({
            'success': True,
            'metadata': metadata
        })

    @app.route('/api/health', methods=['GET'])
    def health_check():
        return jsonify({
            'status': 'ok',
            'service': 'Data Analyst Assistant',
            'version': '1.0.0'
        })

    return app


if __name__ == '__main__':
    app = create_app()
    server_config = config.SERVER_CONFIG
    app.run(
        host=server_config['host'],
        port=server_config['port'],
        debug=server_config['debug']
    )

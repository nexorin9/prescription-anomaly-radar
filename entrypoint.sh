#!/bin/bash
# 科室代开药品异常检测器 - 启动脚本

set -e

echo "=========================================="
echo "  科室代开药品异常检测器"
echo "=========================================="

# 检查环境变量，设置默认值
API_HOST=${API_HOST:-0.0.0.0}
API_PORT=${API_PORT:-8000}
STREAMLIT_PORT=${STREAMLIT_PORT:-8501}

# 创建必要的目录
mkdir -p /app/data /app/logs

# 生成模拟数据（如果 data 目录为空）
if [ ! "$(ls -A /app/data 2>/dev/null)" ]; then
    echo "数据目录为空，生成示例数据..."
    python -m src simulate --generate 1000 --output /app/data/his_orders.csv || true
fi

# 根据启动参数决定运行模式
case "$1" in
    api)
        echo "启动 FastAPI 服务..."
        echo "API 地址: http://${API_HOST}:${API_PORT}"
        uvicorn src.api:app --host "$API_HOST" --port "$API_PORT" --reload
        ;;
    streamlit)
        echo "启动 Streamlit 服务..."
        echo "Web 界面地址: http://localhost:${STREAMLIT_PORT}"
        streamlit run src/app.py --server.port "$STREAMLIT_PORT" --server.address "0.0.0.0"
        ;;
    all)
        echo "启动所有服务 (API + Streamlit)..."
        echo "API 地址: http://localhost:${API_PORT}"
        echo "Web 界面地址: http://localhost:${STREAMLIT_PORT}"
        # 并行启动两个服务
        uvicorn src.api:app --host "$API_HOST" --port "$API_PORT" &
        streamlit run src/app.py --server.port "$STREAMLIT_PORT" --server.address "0.0.0.0" &
        wait
        ;;
    *)
        echo "用法: entrypoint.sh {api|streamlit|all}"
        echo "  api       - 启动 FastAPI 服务"
        echo "  streamlit - 启动 Streamlit Web 界面"
        echo "  all       - 启动所有服务"
        exit 1
        ;;
esac
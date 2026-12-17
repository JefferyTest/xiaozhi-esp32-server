#!/usr/bin/env bash
# 重新构建 manager-api + manager-web 镜像（智控台）：
#   用 Dockerfile-web 多阶段构建：node 18 构建前端 -> maven 构建 Java 后端 -> nginx + JRE 21 运行
#
# 用法：
#   ./build-web-image.sh [选项] [镜像名或镜像:标签]
#
# 参数：
#   [镜像名或镜像:标签]  可选位置参数，指定最终镜像的仓库名或完整标签
#                        例如 xiaozhi-esp32-server 或 xiaozhi-esp32-server:web_1.0.0
#
# 选项：
#   -t, --tag TAG        最终镜像标签，默认 xiaozhi-esp32-server:web_latest
#                        可只写标签名（如 -t web_1.0.0），会自动拼成 xiaozhi-esp32-server:web_1.0.0
#                        也可写完整形式（如 -t myrepo/xiaozhi-web:1.0.0）
#       --no-cache       构建时不使用缓存
#       --platform ARCH  指定目标平台，例如 linux/amd64、linux/arm64（默认使用当前平台）
#       --network MODE   构建时容器网络模式，默认 host（避免 WSL2/容器内 DNS 解析失败），
#                        可传 bridge/default 等恢复 Docker 默认网络
#   -h, --help           显示帮助
#
# 示例：
#   ./build-web-image.sh
#   ./build-web-image.sh -t web_1.0.0
#   ./build-web-image.sh -t 1.0.0
#   ./build-web-image.sh -t web_1.0.0 xiaozhi-esp32-server:web_1.0.0
#   ./build-web-image.sh xiaozhi-esp32-server:web_1.0.0
#   ./build-web-image.sh -t 1.0.0 myrepo/xiaozhi-web
#   ./build-web-image.sh --no-cache --platform linux/amd64
#   ./build-web-image.sh --network bridge

set -euo pipefail

# 脚本所在目录即仓库根目录（Dockerfile 与 main/ 都在这一层）
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# 应用镜像默认仓库名与标签，可通过 -t / 位置参数覆盖
DEFAULT_IMAGE_REPO="xiaozhi-esp32-server"
DEFAULT_IMAGE_TAG="web_latest"
IMAGE_TAG_ARG=""
POSITIONAL=""
IMAGE_TAG=""
NO_CACHE_ARG=""
PLATFORM_ARG=""
# 默认用宿主网络构建：WSL2/Docker bridge 网络下容器内 DNS 常解析失败导致 npm/maven 下载超时
NETWORK_ARG="--network host"

usage() {
    sed -n '2,30p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        -t|--tag)
            [[ $# -ge 2 ]] || { echo "错误: $1 需要参数" >&2; exit 1; }
            IMAGE_TAG_ARG="$2"
            shift 2
            ;;
        --no-cache)
            NO_CACHE_ARG="--no-cache"
            shift
            ;;
        --platform)
            [[ $# -ge 2 ]] || { echo "错误: $1 需要参数" >&2; exit 1; }
            PLATFORM_ARG="--platform $2"
            shift 2
            ;;
        --network)
            [[ $# -ge 2 ]] || { echo "错误: $1 需要参数" >&2; exit 1; }
            NETWORK_ARG="--network $2"
            shift 2
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        -*)
            echo "错误: 未知参数 $1" >&2
            usage >&2
            exit 1
            ;;
        *)
            if [[ -n "$POSITIONAL" ]]; then
                echo "错误: 多余的位置参数 $1" >&2
                usage >&2
                exit 1
            fi
            POSITIONAL="$1"
            shift
            ;;
    esac
done

# 解析最终镜像标签，支持以下写法：
#   -t web_1.0.0                        -> xiaozhi-esp32-server:web_1.0.0
#   -t 1.0.0                            -> xiaozhi-esp32-server:1.0.0
#   -t 1.0.0 xiaozhi-esp32-server:web_1.0.0 -> xiaozhi-esp32-server:1.0.0（-t 覆盖标签）
#   -t web_1.0.0 myrepo/xiaozhi-web     -> myrepo/xiaozhi-web:web_1.0.0
#   xiaozhi-esp32-server:web_1.0.0      -> xiaozhi-esp32-server:web_1.0.0
#   （不传）                             -> xiaozhi-esp32-server:web_latest
resolve_image_tag() {
    local repo="$DEFAULT_IMAGE_REPO"
    local tag="$DEFAULT_IMAGE_TAG"

    # 先处理位置参数：仓库名或完整的 仓库:标签
    if [[ -n "$POSITIONAL" ]]; then
        if [[ "$POSITIONAL" == *:* ]]; then
            repo="${POSITIONAL%:*}"
            tag="${POSITIONAL##*:}"
        else
            repo="$POSITIONAL"
        fi
    fi

    # 再处理 -t：完整 仓库:标签 或仅标签名（仅标签名会覆盖上面的 tag）
    if [[ -n "$IMAGE_TAG_ARG" ]]; then
        if [[ "$IMAGE_TAG_ARG" == *:* ]]; then
            local arg_repo="${IMAGE_TAG_ARG%:*}"
            local arg_tag="${IMAGE_TAG_ARG##*:}"
            if [[ -n "$POSITIONAL" && "$POSITIONAL" == *:* && "$POSITIONAL" != "$IMAGE_TAG_ARG" ]]; then
                echo "错误: -t $IMAGE_TAG_ARG 与位置参数 $POSITIONAL 指定的镜像不一致" >&2
                exit 1
            fi
            repo="$arg_repo"
            tag="$arg_tag"
        else
            tag="$IMAGE_TAG_ARG"
        fi
    fi

    if [[ -z "$repo" || -z "$tag" ]]; then
        echo "错误: 镜像仓库名或标签不能为空（当前: $repo:$tag）" >&2
        exit 1
    fi
    IMAGE_TAG="${repo}:${tag}"
}

resolve_image_tag

# 检查 docker 是否可用
if ! command -v docker >/dev/null 2>&1; then
    echo "错误: 未找到 docker 命令，请先安装 Docker" >&2
    exit 1
fi
if ! docker info >/dev/null 2>&1; then
    echo "错误: Docker 服务未启动或当前用户无权限访问 Docker" >&2
    exit 1
fi

if [[ ! -f Dockerfile-web ]]; then
    echo "错误: 未在 $SCRIPT_DIR 找到 Dockerfile-web" >&2
    exit 1
fi

echo "=========================================="
echo "仓库目录: $SCRIPT_DIR"
echo "输出镜像: $IMAGE_TAG"
echo "构建网络: $NETWORK_ARG"
echo "=========================================="

echo "[1/1] 构建应用镜像: $IMAGE_TAG"
# shellcheck disable=SC2086
docker build $NO_CACHE_ARG $PLATFORM_ARG $NETWORK_ARG \
    -f Dockerfile-web \
    -t "$IMAGE_TAG" \
    .

echo "=========================================="
echo "构建完成: $IMAGE_TAG"
docker image ls --filter "reference=${IMAGE_TAG%%:*}" --format "table {{.Repository}}\t{{.Tag}}\t{{.ID}}\t{{.CreatedSince}}\t{{.Size}}"
echo ""
echo "如需更新正在运行的容器，可执行:"
echo "  docker compose -f /opt/xiaozhi-server/docker-compose_all.yml up -d --force-recreate xiaozhi-esp32-server-web"
echo "（若 docker-compose_all.yml 的 image 仍是远程镜像名，请改为 $IMAGE_TAG 或先执行 docker tag $IMAGE_TAG <compose中的镜像名>）"
echo "=========================================="

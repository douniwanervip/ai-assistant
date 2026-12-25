# ai-assistant

命令行 AI 助手（学习项目）。

## 安装

```bash
pip install -e .
```

## API 认证

API 路由需要通过 `X-API-Key` 请求头认证。可以在项目根目录复制 `.env.example` 为 `.env`，并给 `API_KEY` 设置一个自定义密钥：

```powershell
Copy-Item .env.example .env
# 编辑 .env，将 API_KEY= 改为 API_KEY=你的自定义密钥
ai-assistant-api
```

未配置 `API_KEY` 时，受保护接口返回 `503`；未提供或提供错误的 key 时返回 `401`。请求示例：

```powershell
curl.exe -H "X-API-Key: replace-with-a-secret" http://localhost:8000/api/sessions
python -m pip install -e . 执行
```


 


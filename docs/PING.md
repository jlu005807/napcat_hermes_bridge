# `/ping` 分层连通性检查

`/ping` 用于排查 QQ、NapCat、bridge、Hermes 之间的连接问题。

## 检查项

| 层级 | 检查方式 | 含义 |
|---|---|---|
| Bridge | 能收到 `/ping` 消息 | QQ -> NapCat -> bridge 正常 |
| NapCat | 调用 `get_login_info` | bridge -> NapCat action API 正常 |
| Hermes | 请求 `/v1/models` | bridge -> Hermes API Server 正常 |

## 为什么不用 `/v1/responses`

`/ping` 不调用 `/v1/responses`，因为：

1. 会消耗一次模型请求；
2. 可能污染 conversation；
3. 排查连通性时只需要确认 API Server 是否可访问。

所以本项目使用：

```text
GET /v1/models
```

## 返回示例

### 完全连通

```text
✅ 完全连通

Bridge: ✅ OK - 已收到 QQ 消息
NapCat: ✅ OK - OneBot action 可用，登录 QQ：123456789
Hermes: ✅ OK - profile=default，conversation=qq-main-default-v0
```

### Hermes 不可用

```text
⚠️ 部分连通

Bridge: ✅ OK - 已收到 QQ 消息
NapCat: ✅ OK - OneBot action 可用，登录 QQ：123456789
Hermes: ❌ FAIL - 连接失败：...
```

### NapCat action 异常

```text
⚠️ 部分连通

Bridge: ✅ OK - 已收到 QQ 消息
NapCat: ❌ FAIL - OneBot action 调用失败：...
Hermes: ✅ OK - profile=default，conversation=qq-main-default-v0
```


## 与 `/status` 的区别

`/ping` 用于检查连通性：

```text
Bridge -> NapCat
Bridge -> Hermes
```

`/status` 用于查看当前运行状态：

```text
当前 profile
当前 conversation
Hermes base url
media_dir
artifact_dir
是否托管 Hermes 进程
```

简单理解：

```text
/ping   = 能不能通
/status = 当前配置和状态是什么
```

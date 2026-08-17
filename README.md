# Wake Word Keeper - AstrBot 唤醒词保留

保留被 AstrBot 剥离的自定义唤醒词，避免 LLM 丢失角色名、昵称等语义。

例如用户发送：

```text
hina今天开心吗？
```

AstrBot 触发后，模型可能只收到：

```text
今天开心吗？
```

安装本插件后，会在发送给 LLM 前恢复为：

```text
hina今天开心吗？
```

## 功能

- 支持私聊和群聊
- 支持多个自定义唤醒词
- 支持大小写控制
- 支持保留原始空格
- 默认不会把 `/` 等命令前缀送进 LLM
- 可选调试日志

## 使用

1. 在 AstrBot 的全局唤醒词中添加角色名或昵称，例如：

```text
hina
```

2. 在本插件配置的“需要保留的唤醒词”中添加相同内容。

3. 重载插件即可。

## 状态命令

```text
/wakekeeper_status
```

## License

MIT

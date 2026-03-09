# account_server

在大规模抓取的时候需要大量账号的支持，为了方便管理做成了一个服务。

使用的框架是 Flask。现在已经完成了 mongodb 实现，其他数据库可以自行实现。

account_helper.py 是我封装的获取 account、新增 account 和删除 account 的函数，可以直接使用，还包含了生成用户名和密码的函数。


## 一、API

最近发现了一个很好用的API管理网站[eolinker](https://www.eolinker.com)，界面好看、功能好用，还开源，强烈推荐一下。

本项目的接口已经移到了上面，访问地址是: [account_server API in echolinker](https://sp.eolinker.com/LGbtdj) 。 

## 二、YouTube 视频转写文稿接口（新增）

新增了一个接口用于获取 YouTube 视频字幕/转写文稿的接口内容：

- 路由：`/youtube_transcript`
- 方法：`GET`
- 鉴权：与其他接口一致，使用 `token` 参数

请求参数：

- `video`（必填）：YouTube 视频 URL 或 11 位 video id
- `languages`（可选）：语言优先级，逗号分隔，默认 `zh-Hans,zh,en`

示例：

```bash
curl "http://127.0.0.1:5002/youtube_transcript?token=YOUR_TOKEN&video=https://www.youtube.com/watch?v=dQw4w9WgXcQ&languages=zh-Hans,zh,en"
```

返回结构：

- `data.video_id`：视频 id
- `data.selected_track`：命中的字幕轨道
- `data.available_tracks`：可用字幕轨道列表
- `data.transcript_raw_data`：字幕片段原始列表（text/start/duration）
- `data.transcript_text`：从字幕片段聚合出的纯文本

你也可以直接运行脚本：

```bash
python youtube_transcript.py "https://www.youtube.com/watch?v=dQw4w9WgXcQ" --languages "zh-Hans,zh,en"
```

依赖安装：

```bash
pip install -r requirements.txt
```

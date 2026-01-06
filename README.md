# account_server

在大规模抓取的时候需要大量账号的支持，为了方便管理做成了一个服务。

使用的框架是 Flask。现在已经完成了 mongodb 实现，其他数据库可以自行实现。

account_helper.py 是我封装的获取 account、新增 account 和删除 account 的函数，可以直接使用，还包含了生成用户名和密码的函数。


## 一、API

最近发现了一个很好用的API管理网站[eolinker](https://www.eolinker.com)，界面好看、功能好用，还开源，强烈推荐一下。

本项目的接口已经移到了上面，访问地址是: [account_server API in echolinker](https://sp.eolinker.com/LGbtdj) 。 


## 二、TikTok `creator/item_list` 获取数据 demo

仓库里新增了一个脚本：`tiktok_creator_item_list_demo.py`，参考 `yt-dlp` 的实现参数结构去请求：
`https://www.tiktok.com/api/creator/item_list/`

### 1）准备 cookies（推荐）

TikTok 很容易触发风控，**建议用浏览器登录后导出 cookies**（Netscape 格式）再请求。
常见做法是用浏览器插件导出为 `cookies.txt`（Netscape/Mozilla cookie file）。

### 2）运行

- 已知 `secUid`（最稳定）：

```bash
python3 /workspace/tiktok_creator_item_list_demo.py --cookies /path/to/cookies.txt --secuid "MS4wLjABAAAA..." --pages 1
```

- 只有用户名（脚本会先访问主页解析 `secUid`）：

```bash
python3 /workspace/tiktok_creator_item_list_demo.py --cookies /path/to/cookies.txt --username "some_user" --pages 1
```

加 `--dump-json` 可以直接打印原始 JSON 响应。

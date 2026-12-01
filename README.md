# Wuhan IPTV

武汉电信 IPTV 频道与 EPG 配置整理项目。

## 当前内容

- `config/channel-map.json`：从上游武汉电信 M3U 提取的频道名称、分组和 `tvg-id`。
- `scripts/check_epg.py`：检查频道 `tvg-id` 是否真实存在于 XMLTV 节目单中。

## 重要说明

本仓库**不公开播放地址**。原始 M3U 中包含家庭内网转发地址及 FCC 参数，不应直接提交到公开仓库。请将你自己的 M3U 保存在本地或私有位置。

频道映射目前基于上游 M3U 中的 `tvg-id` 初步整理，**不能把“源里有 ID”直接等同于“EPG 已匹配”**。需要用实际 XMLTV 文件运行校验脚本；没有 ID 或未命中的频道必须继续补充映射。

## EPG 测试地址

可先用以下 XMLTV 服务做兼容性和覆盖率测试：

- 全量节目单：`https://epg.wwwsta.com/download/e.xml.gz`
- 备用来源（51zmt）：`https://epg.51zmt.top:8001/e.xml.gz`

第三方 EPG 的频道覆盖和更新情况可能变化；本项目不会把未经核验的 ID 标记为已匹配。

## 校验方法

下载其中一个 XMLTV 文件到本地，例如保存为 `epg.xml.gz`，然后执行：

```bash
python3 scripts/check_epg.py epg.xml.gz
```

脚本会分别报告：已匹配、ID 在 XMLTV 中不存在、源 M3U 没有 ID 的频道。

## 来源

原始频道信息参考 [MrEsquire/myiptv](https://github.com/MrEsquire/myiptv) 的 `wuhan-IPTV-FCC.m3u`。本项目仅提取频道元数据，不复制其播放 URL。

EPG 服务参考公开的 XMLTV 服务说明，实际可用性以服务端响应为准。

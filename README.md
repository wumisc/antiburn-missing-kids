# 公益找孩子 · 开放数据接口（antiburn-kids/v1）

一份**可被任何 App 接入**的公益寻亲数据接口。数据来自宝贝回家寻子网「家寻宝贝 / 宝贝寻家」栏目，规范化成一份 JSON，附带页面布局规范（`layout.json`），接入方不用猜字段、不用自己想排版。

原用途是 [antiburn 防烧屏模块](https://github.com/wumisc/antiburn) 的首页公益板块；现在独立出来，任何 App、网页、小组件都能直接读。

| 项目 | 值 |
| --- | --- |
| 主地址 | `https://raw.githubusercontent.com/wumisc/antiburn-missing-kids/main/kids.json` |
| 备用地址（国内更快） | `https://cdn.jsdelivr.net/gh/wumisc/antiburn-missing-kids@main/kids.json` |
| 布局规范 | `https://raw.githubusercontent.com/wumisc/antiburn-missing-kids/main/layout.json` |
| 结构校验 | [`schema.json`](schema.json)（JSON Schema draft-07） |
| 格式 | UTF-8 JSON，约 10 KB |
| 更新 | 每 2 天抓取一次，`updated` 变化即代表有新数据 |
| 跨域 | 两个地址都返回 `Access-Control-Allow-Origin: *`，网页可直接 fetch |
| 鉴权 | 无需 token、无需 key、无请求频率锁（请自觉缓存） |

## 快速接入

```kotlin
// Android / Kotlin：一天最多拉一次，其余时间读本地缓存
val url = URL("https://raw.githubusercontent.com/wumisc/antiburn-missing-kids/main/kids.json")
val text = (url.openConnection() as HttpURLConnection).run {
    connectTimeout = 8000; readTimeout = 12000
    inputStream.bufferedReader().readText()
}
val doc = JSONObject(text)
val kids = doc.optJSONArray("items")               // 家寻宝贝
val findHome = doc.optJSONArray("items_findhome")  // 宝贝寻家，可能为空
```

```js
// 网页 / 小程序 / RN
const doc = await fetch("https://raw.githubusercontent.com/wumisc/antiburn-missing-kids/main/kids.json")
  .then(r => r.json());
console.log(doc.items[0], doc.contact.tel, doc.notice);
```

**渲染约定**：字段可能为空、`items_findhome` 可能整体缺失——一律「没有就跳过这一行」，不要因为缺字段报错或显示 `null`。

## 顶层字段

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `schema` | int | 数据版本，当前 `1`。只增字段不改语义。 |
| `api` | string | 接口标识 `antiburn-kids/v1`。 |
| `layout` | string | 布局规范文件名，指向 `layout.json`。 |
| `updated` | string | 抓取时间（ISO-8601 UTC）。 |
| `source` / `source_url` | string | 来源描述与官网地址，页脚展示用。 |
| `notice` | string | 免责与线索指引。**必须展示**，或至少展示「发现线索请拨 110」。 |
| `contact` | object | 官方联系方式：`tel` / `mobile` / `email` / `qq_group` / `service_time`。随数据下发，不要硬编码。 |
| `items` | array | **家寻宝贝**：家长找孩子，按注册日期倒序。 |
| `items_findhome` | array | **宝贝寻家**：孩子找家，方向相反，必须分开展示；可能为空。 |

## 单条启事字段

`id`（启事编号，唯一）、`name`、`gender`、`birth`、`height`、`type`（被拐/遗弃/走失…）、`lost_time`、`lost_place`、`feature`、`reg_date`、`category`（`家寻宝贝` 或 `宝贝寻家`）、`url`（原文页）、`photo`（照片，可能为空或防盗链）。

细节见 [`schema.json`](schema.json)。

## 布局规范

[`layout.json`](layout.json) 把 antiburn 现在的界面**原样**描述成机器可读的结构，接入方可以直接照做，也可以只取字段顺序：

- `tokens`：圆角、内边距、缩略图 72dp、详情大图 280dp 等参考值（像素可按自家设计系统换算）。
- `home_card`：一行三块——`照片 / 文字列 / 箭头`；文字列顺序是 **类别 → 姓名，性别，类型 → 时间 + 走失·失散 + 地点（最多两行）**。
- `rotate`：4 个槽位（家寻 ×2、寻家 ×2），每 2 天各前进一位，`updated` 变化时归零；某类为空就整块不渲染。
- `detail_page`：大图 → `姓名 · 性别 · 类型` → 六条字段（出生日期 / 失踪时身高 / 走失时间 / 走失地点 / 体貌特征 / 登记日期）→ 两个按钮（原文 / 官网）→ 官方联系卡 → 免责声明 → 数据来源页脚。
- `a11y`：整卡一个读屏节点，模板 `公益寻亲，{category}，{name}，{gender}，{type}，{lost_time}{verb}{lost_place}，点按查看详情`。
- `do_not`：不要合并两类、不要改联系方式、不要打码或滤镜照片、不要「美化」姓名与地点。

## 接入建议

1. **缓存 24 小时**：公益信息不是行情，一天一拉足够，也避免把 GitHub 的匿名额度耗掉。
2. **照片自己缓存**：`photo` 指向宝贝回家站点，可能有防盗链；建议按 `id` 命名缓存，换人时删旧图。
3. **断网要有兜底**：至少保留上一次成功拉到的整份 JSON，断网时照常展示。
4. **失败不要清空界面**：拉取失败就继续用缓存，不要显示「暂无数据」。

## 合规红线

- 仅限公益传播。**不得商用**（含付费墙、广告变现、会员内容），不得转售数据。
- 不得篡改姓名、性别、时间、地点、照片；不得打码、裁剪主体、加滤镜。
- 不得替换或隐藏 `url` 与 `contact` 里的官方联系方式。
- 不得把启事信息用于训练模型、画像、人脸比对或任何识别用途。
- 展示页面必须保留「发现线索请拨 110」与来源说明。

## 数据来源与维护

- 数据源：宝贝回家寻子网 baobeihuijia.com，信息版权归宝贝回家志愿者协会与登记人所有。
- 抓取脚本：本仓库 [`tools/fetch_missing_kids.py`](tools/fetch_missing_kids.py)（纯标准库，可单独运行）；合格条目不足 3 条时**不覆盖旧数据**，避免接口突然变空。
- 自动更新：模板在 [`tools/update-workflow.yml`](tools/update-workflow.yml)。想开定时抓取，二选一：
  - GitHub Actions：把模板复制到 `.github/workflows/update.yml` 提交（需要带 `workflow` 权限的 token）；
  - 任意一台服务器：`0 19 */2 * * cd /path && python3 tools/fetch_missing_kids.py --out kids.json && git commit -am data && git push`。
- 版本策略：新增字段不升 `schema`；字段语义变更或删除才升到 `2`，并保留旧文件一段时间。

发现线索请拨 **110**，或直接联系宝贝回家官方。

# 拾词 · 单词背诵小站

一个面向学生日常使用的简约单词背诵网站，使用 Flask + SQLite 开发。

## 功能

- 录入、搜索和删除单词
- 英译中 / 中译英默写
- 全词库随机抽背
- 标记并集中复习不熟单词
- 简单记忆曲线：答错 10 分钟后重现，答对后按 1 / 2 / 4 / 7 / 15 / 30 天逐级复习
- 今日待复习、正确率、词库总量等学习统计
- 响应式界面，支持手机使用

## 启动

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app.py
```

打开 `http://127.0.0.1:5000`。数据库会在首次启动时自动创建。

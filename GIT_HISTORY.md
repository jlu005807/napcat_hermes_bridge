# Git 历史说明

这个仓库由对话过程中生成的多个版本整理而来。每个关键 ZIP 版本被整理为一个 Git commit，最终代码停留在 `0.5.4-final-polish`。

## 提交作者

```text
jlu005807 <1289406660@qq.com>
```

仓库本地 Git 配置也已设置为：

```bash
git config user.name
# jlu005807

git config user.email
# 1289406660@qq.com
```

## 提交历史

```text
4a0a549 chore: initial NapCat Hermes bridge scaffold
a1fb458 feat: add layered ping diagnostics
a1a69a7 fix: support Hermes default profile
cbcb66e feat: add media upload and artifact sending
98d2563 docs: expand setup and architecture documentation
8c22a89 feat: add env hot reload support
6d2aae2 chore: polish stability and maintenance docs
faba5a5 fix: apply stability fixes before WSL release
1e944a4 chore: finalize WSL all-in-one release
96649ee fix: decouple OneBot lifecycle from Hermes gateway
849f834 fix: use Hermes gateway stop and run replace
10cfb16 chore: final syntax and packaging checks
657aff5 feat: add model command foundation
bdea780 feat: support Hermes-style model syntax
e98d4f6 feat: enhance status diagnostics
4b1c698 chore: slim status output
9e42b13 docs: final polish and release checklist
d5b3096 docs: add generated git history summary
```

## 最终版本重点

```text
1. WSL all-in-one：NapCat / Hermes / bridge 都在 WSL 运行
2. Hermes gateway 与 OneBot WebSocket 生命周期解耦
3. profile 切换使用 gateway stop + gateway run --replace
4. /model 支持 Hermes 风格模型切换语法
5. /status 返回精简系统状态
6. 非管理员管理命令会作为普通对话处理
7. 支持用户上传图片/文件和 artifact 返回
8. 打包排除 .env、logs、缓存和运行数据
```

## 推送到 GitHub

```bash
git remote add origin git@github.com:<your-name>/<repo-name>.git
git branch -M main
git push -u origin main
```


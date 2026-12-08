# 笑笑的网站<br>xiaoxiao's website

🇨🇳你好！🇬🇧Hello! 🇫🇷Bonjour! 🇪🇸Hola! 🇷🇺привет! 🇸🇦 مرحباً 


My name is `"xiaoxiao"` (“笑笑”, Pronounced as "/ɕjɑʊ˥˩/ /ɕjɑʊ˥˩/" in [IPA](https://www.internationalphoneticalphabet.org). In Mandarin It means "**Smile!** 😊"). You can call me "Wayne / Winnie". Welcome to [my personal website](https://smilingwayne.github.io/me/)!

Glad to meet you here in cyber world! Hope you also like this place! Feel free to drop by for a cup of coffee ☕️~

Initially, it was built for reading notes and knowledge sharing. Later it evolved into a diversified personal website. Now you can find not only aforementioned contents but self-learning notes, personal thoughts, site-building guidelines and so on.

Features, contents update log and bug-fix records can be found in [Issues of the repo](https://github.com/SmilingWayne/me/issues/), since July 28, 2024. The browser counts of each page begins at May 20, 2025.

Enjoy yourself!

----

👋 你好！你可以叫我笑笑！

很高兴在网络世界遇到你！希望你同样喜欢这里。欢迎你有空来这里喝一杯咖啡☕️ ～

最初，本站点只是用于记录读书笔记和知识分享。后来，变成了一个内容庞杂的个人网站。现在你还能找到学习笔记、个人思考、网站搭建指南等等内容。

你可以在本站点的 [Issue](https://github.com/SmilingWayne/me/issues/) 中找到本站点的功能更新、内容更新和 Bug 修复记录，起始时间 July 28, 2024。页面的浏览量记录始于 May 20, 2025.


------

# Tools and deployment

- Framework: [Zensical](https://zensical.org/docs/), pinned to `0.1.5` in `requirements.txt`.
- Configuration: `zensical.toml`; the site no longer uses MkDocs or `mkdocs.yml`.
- Hosting: [GitHub Pages](https://pages.github.com), published with the official Pages Actions workflow in `.github/workflows/update.yml`.
- Native features: search, tags, Git authors, Git creation/revision dates, and Python macros. Word counts are omitted in this migration.
- Images: [PicGo](https://picgo.github.io/PicGo-Doc/) and the existing [image repository](https://github.com/SmilingWayne/picsrepo).
- Font: [霞鹜文楷](https://github.com/lxgw/LxgwWenKai-Screen).

## Local development

Use Python 3.11 or later (CI uses Python 3.13):

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
zensical serve
```

Open the local address printed by Zensical. Build the production site with:

```sh
zensical build --clean
```

Generated `site/` and `.cache/` directories are ignored by Git. Clone the repository with full Git history so author and date information is available.

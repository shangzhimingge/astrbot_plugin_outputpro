# 彩色 Emoji 资源

文转图片使用本目录的离线 Noto Color Emoji 图集。键帽、肤色、旗帜和家庭等组合按完整 Emoji 匹配。图集不含的序列继续使用主题字体。

图集来自 [Noto Color Emoji 2D](https://github.com/googlefonts/noto-emoji/blob/e20cbc2bbec1926686be9f9bee7d1d2cfa1fea0e/2D/fonts/NotoColorEmoji.ttf)。资源经缩放、排版并重新编码为 WebP，使用 SIL Open Font License 1.1。见 [OFL.txt](OFL.txt)。

使用 `emoji==2.15.0`、Pillow 和 fontTools 可重新生成图集。

```shell
python tools/build_emoji_atlas.py /path/to/NotoColorEmoji.ttf t2i_style/emoji
```

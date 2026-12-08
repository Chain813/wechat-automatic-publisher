from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from PIL import Image, ImageDraw

from core.shared.article_utils import process_article_content


def test_ai_first_article_uses_cover_api_within_shared_budget(tmp_path):
    from core.shared import article_photos

    cover = tmp_path / "cover.jpg"
    Image.new("RGB", (1584, 672), "white").save(cover)
    publisher = Mock()
    publisher.upload_image.return_value = "brand-cover"
    article = "正文。\n\n【此处插入配图：检索｜提问 → 资料 → 回答】"
    with patch("config.MAX_AI_IMAGES_PER_ARTICLE", 1), patch.object(
        article_photos, "generate_jiyan_cover", return_value=str(cover), create=True
    ) as generate, patch.object(article_photos, "download_image", return_value=None) as body_generate, patch.object(
        ImageDraw.ImageDraw, "text", autospec=True
    ) as draw_text:
        body, stats = process_article_content(article, publisher, cover_title="检索为何出错", use_ai_first=True)

    generate.assert_called_once()
    assert "检索为何出错" in generate.call_args.args[0]
    body_generate.assert_not_called()
    publisher.upload_image.assert_called_once()
    draw_text.assert_not_called()
    assert "封面由 AI 生成" in body
    assert stats["thumb_id"] == "brand-cover"
    assert stats["image_count"] == 0
    assert "提问" in body


def test_ai_first_cover_fallback_has_no_text():
    publisher = Mock()
    publisher.upload_image.return_value = "fallback"
    with patch("config.MAX_AI_IMAGES_PER_ARTICLE", 0), patch.object(
        ImageDraw.ImageDraw, "text", autospec=True
    ) as draw_text:
        _, stats = process_article_content("正文。", publisher, cover_title="主题", use_ai_first=True)
    assert stats["thumb_id"] == "fallback"
    draw_text.assert_not_called()


def test_default_article_ai_image_cap_supports_cover_plus_three_body_images():
    import config

    assert config.MAX_AI_IMAGES_PER_ARTICLE == 4


def test_hotspot_shared_budget_generates_cover_body_and_diagrams_up_to_cap(tmp_path):
    from core.shared import article_photos
    from utils import image_handler

    cover = tmp_path / "cover.jpg"
    hero = tmp_path / "hero.jpg"
    diag = tmp_path / "diag.jpg"
    Image.new("RGB", (1584, 672), "white").save(cover)
    Image.new("RGB", (900, 500), "white").save(hero)
    Image.new("RGB", (1200, 900), "white").save(diag)

    publisher = Mock()
    publisher.upload_image.return_value = "brand-cover"
    publisher.upload_news_image.side_effect = [
        "https://mmbiz.qpic.cn/hero.jpg",
        "https://mmbiz.qpic.cn/diag1.jpg",
        "https://mmbiz.qpic.cn/diag2.jpg",
    ]
    article = (
        "## 一\n\n正文一。\n\n【此处插入配图：一束光穿过狭长玻璃走廊】\n\n"
        "## 二\n\n正文二。\n\n【此处绘制示意图：证据位置｜开头 → 中间 → 末尾】\n\n"
        "## 三\n\n正文三。\n\n【此处绘制图表：长度对比｜短输入 99.3% vs 32K 69.7%】\n\n"
        "## 四\n\n正文四。\n\n【此处绘制流程图：超出上限的第四张｜步骤一 → 步骤二】\n"
    )

    with patch("config.MAX_AI_IMAGES_PER_ARTICLE", 4), patch.object(
        article_photos, "generate_jiyan_cover", return_value=str(cover)
    ) as mock_cover, patch.object(
        article_photos, "download_image", return_value=str(hero)
    ) as mock_body, patch.object(
        image_handler, "generate_nano_banana_diagram", return_value=str(diag)
    ) as mock_diagram:
        body, stats = process_article_content(
            article, publisher, cover_title="长上下文位置效应", use_ai_first=True, nano_banana_diagrams=True
        )

    mock_cover.assert_called_once()
    mock_body.assert_called_once()
    assert mock_diagram.call_count == 2
    assert stats["thumb_id"] == "brand-cover"
    assert stats["image_count"] == 3
    assert "https://mmbiz.qpic.cn/hero.jpg" in body
    assert "https://mmbiz.qpic.cn/diag1.jpg" in body
    assert "https://mmbiz.qpic.cn/diag2.jpg" in body
    assert "超出上限的第四张" in body


def test_hotspot_cover_plus_two_diagrams_without_photo_placeholder(tmp_path):
    from core.shared import article_photos
    from utils import image_handler

    cover = tmp_path / "cover.jpg"
    diag = tmp_path / "diag.jpg"
    Image.new("RGB", (1584, 672), "white").save(cover)
    Image.new("RGB", (1200, 900), "white").save(diag)

    publisher = Mock()
    publisher.upload_image.return_value = "brand-cover"
    publisher.upload_news_image.side_effect = [
        "https://mmbiz.qpic.cn/diag1.jpg",
        "https://mmbiz.qpic.cn/diag2.jpg",
    ]
    article = (
        "## 一\n\n【此处绘制示意图：证据位置｜开头 → 中间 → 末尾】\n\n"
        "## 二\n\n【此处绘制流程图：对照实验｜固定顺序 → 改写问法】\n"
    )

    with patch("config.MAX_AI_IMAGES_PER_ARTICLE", 4), patch.object(
        article_photos, "generate_jiyan_cover", return_value=str(cover)
    ) as mock_cover, patch.object(
        image_handler, "generate_nano_banana_diagram", return_value=str(diag)
    ) as mock_diagram:
        body, stats = process_article_content(
            article, publisher, cover_title="长上下文对照", use_ai_first=True, nano_banana_diagrams=True
        )

    mock_cover.assert_called_once()
    assert mock_diagram.call_count == 2
    assert stats["thumb_id"] == "brand-cover"
    assert stats["image_count"] == 2
    assert "https://mmbiz.qpic.cn/diag1.jpg" in body
    assert "https://mmbiz.qpic.cn/diag2.jpg" in body


def test_review_report_blocks_zero_body_images_when_required():
    from core.shared.article_utils import _print_review_report

    assert _print_review_report("合法标题", 1800, 0, [], True, "摘要", min_images=1) is False
    assert _print_review_report("合法标题", 1800, 2, [], True, "摘要", min_images=1) is True
    assert _print_review_report("合法标题", 1800, 0, [], True, "摘要") is True


def test_photo_slots_credit_the_original_work_and_reuse_cover():
    from core.shared import article_photos

    def find_photo(query, directory):
        if query == "missing":
            return None
        path = Path(directory) / "solar.jpg"
        Image.new("RGB", (640, 420)).save(path)
        return SimpleNamespace(path=str(path), title="Solar <roof>", creator="A & B",
                               source_url="https://example.org/work/42",
                               license_name="CC BY 4.0", license_url="https://creativecommons.org/licenses/by/4.0/")

    publisher = Mock()
    publisher.upload_news_image.return_value = "https://mmbiz.qpic.cn/photo.jpg"
    publisher.upload_image.return_value = "cover-id"
    article = "开头。\n\n【此处插入配图：missing】\n\n第二段。\n\n【此处插入配图：solar panel】"
    article += "\n\n【此处插入配图：solar panel】"
    with patch.object(article_photos, "find_source_photo", side_effect=find_photo) as lookup, \
         patch.object(article_photos, "download_image", return_value=None) as generate:
        body, stats = process_article_content(article, publisher, cover_title="屋顶光伏")
    assert lookup.call_count == 2
    assert [call.args[0] for call in generate.call_args_list] == ["missing"]
    assert stats["thumb_id"] == "cover-id"
    assert stats["image_count"] == 1
    assert body.index("第二段") < body.index("<img")
    assert "A &amp; B" in body and "Solar &lt;roof&gt;" in body
    assert "https://example.org/work/42" in body and "CC BY 4.0" in body
    assert "封面" in body and "【此处" not in body
    publisher.upload_news_image.assert_called_once()
    assert not Path(publisher.upload_news_image.call_args.args[0]).exists()


def test_missing_photo_leaves_text_and_uses_title_card():
    from core.shared import article_photos

    publisher = Mock()
    publisher.upload_image.return_value = "card-id"
    with patch.object(article_photos, "find_source_photo", return_value=None), \
         patch.object(article_photos, "download_image", return_value=None):
        body, stats = process_article_content("正文。\n\n【此处插入配图：missing】", publisher, cover_title="屋顶光伏")
    assert stats["thumb_id"] == "card-id" and stats["image_count"] == 0
    assert "正文" in body and "【此处" not in body and "图片来源" not in body
    publisher.upload_news_image.assert_not_called()
    assert "AI 示意图" not in body


def test_generated_illustration_is_labelled_in_body_and_on_cover():
    from core.shared import article_photos
    from PIL import ImageDraw

    def generate(keyword, directory, *, allow_title_card):
        assert keyword == "edge device" and not allow_title_card
        Path(directory).mkdir(parents=True, exist_ok=True)
        path = Path(directory) / "illustration.jpg"
        Image.new("RGB", (640, 420), "steelblue").save(path)
        return str(path)

    publisher = Mock()
    publisher.upload_news_image.return_value = "https://mmbiz.qpic.cn/illustration.jpg"
    publisher.upload_image.return_value = "ai-cover"
    with patch.object(article_photos, "find_source_photo", return_value=None), \
         patch.object(article_photos, "download_image", side_effect=generate) as generate_image, \
         patch.object(ImageDraw.ImageDraw, "text", autospec=True, side_effect=ImageDraw.ImageDraw.text) as draw:
        body, stats = process_article_content("正文。\n\n【此处插入配图：edge device】", publisher, cover_title="端侧推理")
    assert stats["thumb_id"] == "ai-cover" and stats["image_count"] == 1
    assert "AI 示意图" in body and "资料图" not in body
    assert body.index("illustration.jpg") < body.index("AI 示意图")
    assert "AI 示意图" in [call.args[2] for call in draw.call_args_list]
    generate_image.assert_called_once()


def test_later_real_photo_gets_cover_and_only_missing_slot_gets_ai_caption(tmp_path):
    from bs4 import BeautifulSoup
    from core.shared import article_photos

    real = tmp_path / "original.jpg"
    Image.new("RGB", (640, 420), "green").save(real)
    photo = SimpleNamespace(path=str(real), title="Rooftop panels", creator="Lin",
                            source_url="https://example.org/solar", license_name="CC BY 4.0",
                            license_url="https://creativecommons.org/licenses/by/4.0/")
    publisher = Mock()
    publisher.upload_news_image.side_effect = lambda path: "https://mmbiz.qpic.cn/" + Path(path).name
    publisher.upload_image.return_value = "photo-cover"
    article = "开头。\n\n【此处插入配图：missing】\n\n实拍。\n\n【此处插入配图：panels】"
    with patch.object(article_photos, "find_source_photo", side_effect=lambda kw, _: photo if kw == "panels" else None), \
         patch.object(article_photos, "download_image", return_value="illustration.jpg") as generate, \
         patch.object(article_photos, "label_ai_cover") as label:
        body, stats = process_article_content(article, publisher, cover_title="光伏板")
    assert stats["image_count"] == 2 and stats["thumb_id"] == "photo-cover"
    figures = BeautifulSoup(body, "html.parser").find_all("img")
    assert figures[0]["src"].endswith("illustration.jpg")
    assert figures[0].parent.find_next_sibling("p").get_text() == "AI 示意图"
    assert "封面及正文资料图" in figures[1].parent.find_next_sibling("p").get_text()
    assert generate.call_count == 1 and generate.call_args.args[0] == "missing"
    label.assert_not_called()


def test_model_only_download_never_returns_local_title_card(tmp_path):
    from utils import image_handler

    with patch("config.GEMINI_IMAGE_SERVICE_URL", ""), \
         patch.object(image_handler, "_get_gemini_key_pool", return_value=SimpleNamespace(size=0)), \
         patch.object(image_handler, "_get_qwen_key_pool", return_value=SimpleNamespace(size=0)), \
         patch("config.SD_ENABLED", False), \
         patch.object(image_handler, "generate_default_cover") as card:
        assert image_handler.download_image("storage", tmp_path, allow_title_card=False) is None
    card.assert_not_called()


def test_cover_only_decodes_qwen_result_and_adds_disclosure():
    import base64
    from io import BytesIO
    from core.shared import article_photos
    from utils import image_handler

    png = BytesIO()
    Image.new("RGB", (900, 500), "teal").save(png, format="PNG")
    data_uri = "data:image/png;base64," + base64.b64encode(png.getvalue()).decode("ascii")
    response = {"output": {"choices": [{"message": {"content": [{"image": data_uri}]}}]}}
    publisher = Mock()
    def upload_cover(path):
        with Image.open(path) as image:
            assert image.size == (900, 383)
        return "qwen-cover"
    publisher.upload_image.side_effect = upload_cover
    image_handler.reset_image_cache()
    try:
        with patch.object(article_photos, "find_source_photo", return_value=None), \
             patch("config.GEMINI_IMAGE_SERVICE_URL", ""), \
             patch.object(image_handler, "_get_gemini_key_pool", return_value=SimpleNamespace(size=0)), \
             patch.object(image_handler, "_get_qwen_key_pool", return_value=SimpleNamespace(size=1)), \
             patch.object(image_handler, "_qwen_post_with_rotation", return_value=(200, response)) as post:
            body, stats = process_article_content("本文无正文插图。", publisher, cover_title="只配封面的文章")
    finally:
        image_handler.reset_image_cache()
    assert stats["thumb_id"] == "qwen-cover" and stats["image_count"] == 0
    assert "AI 示意图" in body
    post.assert_called_once()
    publisher.upload_news_image.assert_not_called()


def test_github_uploaded_screenshot_uses_original_page_as_credit():
    cdn = "https://mmbiz.qpic.cn/screenshot/q1"
    page = "https://github.com/example/project#readme"
    publisher = Mock()
    with patch("core.shared.article_utils.requests.get") as download:
        body, stats = process_article_content(
            f"项目截图\n\n【GITHUB配图：{cdn}】\n\n【GITHUB配图：https://example.net/unlisted.jpg】",
            publisher, github_sources={cdn: page},
        )
    download.assert_not_called()
    publisher.upload_news_image.assert_not_called()
    assert stats["image_count"] == 1 and page in body and cdn in body
    assert "图片来源" in body and "unlisted" not in body


def test_collection_keeps_project_page_after_rehosting_screenshot(tmp_path):
    from core.github import workflow

    screenshot = tmp_path / "readme.png"
    Image.new("RGB", (320, 180)).save(screenshot)
    project = {"repo": "example/project"}
    publisher = Mock()
    cdn = "https://mmbiz.qpic.cn/project-preview"
    publisher.upload_news_image.return_value = cdn
    with patch.object(workflow, "take_github_readme_screenshot", return_value=str(screenshot)), \
         patch.object(workflow, "get_repo_code_snippet", return_value=("", "")):
        workflow._ensure_deep_images([project], publisher)
    assert project["image_urls"] == [cdn]
    assert project["image_sources"] == {cdn: "https://github.com/example/project#readme"}

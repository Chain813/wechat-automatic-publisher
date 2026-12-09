import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from PIL import Image


class TestPureVisualAndCostControl(unittest.TestCase):
    def test_local_editorial_prompt_enforces_zero_text_and_bans_flowcharts(self):
        from utils import image_handler

        with patch.object(image_handler, "_can_use_llm_prompt_director", return_value=False):
            prompt = image_handler._build_ai_image_prompt(
                "可信数据空间｜数据提供方 → 隐私计算 → 数据使用方"
            )

        self.assertIn("纯视觉无字", prompt)
        self.assertIn("严禁流程图", prompt)
        self.assertIn("严禁竖版", prompt)
        self.assertIn("2.35:1", prompt)
        self.assertNotIn("主标题“", prompt)
        self.assertNotIn("卡片之间用", prompt)

    def test_llm_visual_director_uses_thread_context_and_disables_prompt_extend(self):
        from utils import image_handler

        rich_prompt = (
            "一幅16:9宽屏横版《经济学人》风格纯视觉概念插画，浅灰白微纹理纸面留白，"
            "中央70%安全区内描绘两座磨砂玻璃门之间被一枚深岩灰与珊瑚红封条隔断的金属海缆接口，"
            "柔和棚拍漫射光，极简雕塑质感。"
        )

        captured_args = {}

        def fake_llm(prompt, system_content="", **kwargs):
            captured_args["prompt"] = prompt
            captured_args["system_content"] = system_content
            return rich_prompt

        fake_resp_body = {"output": {"choices": [{"message": {"content": [{"image": "https://img.example/a.png"}]}}]}}

        with (
            patch.object(image_handler, "_can_use_llm_prompt_director", return_value=True),
            patch("core.shared.llm.call_deepseek_with_retry", side_effect=fake_llm),
            patch.object(image_handler, "_qwen_post_with_rotation", return_value=(200, fake_resp_body)) as mock_post,
            patch.object(image_handler, "_save_image_from_url", return_value="mocked.png"),
        ):
            with image_handler.ai_prompt_context(
                article_title="商务部回应 FCC 拟禁止中国三大运营商直接获取美国互联网电话号码资源",
                section_context="## 切断直连意味着什么\n中国三大运营商此前可直接申请北美号码段，FCC 新规拟取消该直连资格。",
                slot_index=1,
            ):
                out = image_handler._try_qwen_image_gen(
                    "海缆号段直连受阻的金属门封条隐喻",
                    "tmp_dir",
                )

        self.assertEqual(out, "mocked.png")
        self.assertIn("商务部回应 FCC", captured_args["prompt"])
        self.assertIn("切断直连意味着什么", captured_args["prompt"])
        self.assertIn("100% 纯视觉无字", captured_args["system_content"])

        posted_body = mock_post.call_args.args[1]
        sent_text = posted_body["input"]["messages"][0]["content"][0]["text"]
        self.assertIn(rich_prompt, sent_text)
        self.assertIn("严禁流程图", sent_text)
        self.assertIn("严禁竖版", sent_text)
        self.assertFalse(posted_body["parameters"]["prompt_extend"])

    def test_llm_visual_director_rejects_flowchart_or_text_render_output(self):
        from utils import image_handler

        bad_llm_prompt = (
            "顶部粗体主标题“三步走架构”，下方三张卡片从左到右箭头串联流程图，标注简体中文“第一阶段”。"
        )
        with (
            patch.object(image_handler, "_can_use_llm_prompt_director", return_value=True),
            patch("core.shared.llm.call_deepseek_with_retry", return_value=bad_llm_prompt),
        ):
            out = image_handler._build_ai_image_prompt("数据中心算力博弈", slot_index=0)

        self.assertNotIn("三步走架构", out)
        self.assertIn("纯视觉无字", out)
        self.assertIn("严禁流程图", out)

    def test_llm_visual_director_accepts_negated_bans_and_strips_decorative_quotes(self):
        from utils import image_handler

        valid_prompt = (
            "一幅16:9宽屏横版纯视觉概念插画，浅灰白留白，中央展示“悬浮的天平”与一枚深岩灰石块，"
            "严禁流程图、箭头连线，无主标题与副标题，柔和棚拍漫射光。"
        )
        with (
            patch.object(image_handler, "_can_use_llm_prompt_director", return_value=True),
            patch("core.shared.llm.call_deepseek_with_retry", return_value=valid_prompt),
        ):
            out = image_handler._build_ai_image_prompt("算力估值天平", slot_index=0)

        self.assertIn("悬浮的天平", out)
        self.assertNotIn("“", out)
        self.assertNotIn("”", out)
        self.assertIn("严禁竖版", out)

    def test_structured_card_strips_markdown_html_without_leaking_escaped_tags(self):
        from core.shared.article_utils import process_article_content

        md_article = (
            "## 对比\n\n正文段落。\n\n"
            "【此处绘制图表：估值对比｜**英伟达 8.4x** vs `AMD 29x`】\n\n"
            "【此处绘制图表：链路｜*步骤1* → **步骤2** → `步骤3`】\n"
        )
        html_body, _ = process_article_content(md_article, Mock(), skip_photo_images=True)
        self.assertIn("英伟达 8.4x", html_body)
        self.assertIn("AMD 29x", html_body)
        self.assertIn("步骤2", html_body)
        self.assertNotIn("&lt;strong&gt;", html_body)
        self.assertNotIn("&lt;code&gt;", html_body)
        self.assertNotIn("&lt;em&gt;", html_body)

    def test_hotspots_workflow_passes_use_ai_first_for_single_hero_after_critic(self):
        from core.hotspots.workflow import ParallelPublishNode
        from core.plugins.base import HotspotItem

        node = ParallelPublishNode()
        pub = Mock()
        pub.access_token = "tok"
        topic = HotspotItem(title="英伟达市值波动与算力格局", url="https://example.com/nv")

        valid_article = (
            "## 第一节冲突\n\n" + ("这是有 **事实依据** 的 **深度分析** 段落，涉及 **111 名** 与 **54 起**。" * 25) + "\n\n"
            "> 金句一。\n\n【此处插入配图：悬在玻璃门前的铜锁隐喻】\n\n"
            "## 第二节对照\n\n" + ("这是 **第二部分** 关于 **算力芯片** 与 **估值** 的拆解。" * 25) + "\n\n"
            "> 金句二。\n\n【此处绘制图表：对比｜A 8.4x vs B 29x】\n\n"
            "## 第三节收束\n\n" + ("这是 **第三部分** 关于 **工程落地** 的讨论。" * 25) + "\n\n"
            "> 金句三。\n\n【此处绘制图表：链路｜步骤1 → 步骤2】\n"
        )

        with (
            patch("core.hotspots.workflow.generate_article", return_value=f"```markdown\n{valid_article}\n```"),
            patch("core.hotspots.workflow.generate_digest", return_value="冷静摘要"),
            patch("core.hotspots.workflow.process_article_content", return_value=("<h2>OK</h2>", {
                "word_count": 2000, "image_count": 1, "sensitive_words": [], "thumb_id": "thumb-1", "html_bytes": 1024,
            })) as mock_proc,
            patch("core.hotspots.workflow.publish_article", return_value=(True, None)),
        ):
            _, ok, err = node._publish_single_topic(topic, pub)

        self.assertTrue(ok, err)
        mock_proc.assert_called_once()
        self.assertTrue(mock_proc.call_args.kwargs.get("use_ai_first"))
        self.assertTrue(mock_proc.call_args.kwargs.get("nano_banana_diagrams"))
        self.assertNotIn("```markdown", mock_proc.call_args.args[0])

    def test_hotspots_workflow_rejects_article_with_zero_body_images(self):
        from core.hotspots.workflow import ParallelPublishNode
        from core.plugins.base import HotspotItem

        node = ParallelPublishNode()
        pub = Mock()
        pub.access_token = "tok"
        topic = HotspotItem(title="长上下文测试无正文图拦截", url="https://example.com/no-body-img")

        valid_article = (
            "## 第一节\n\n" + ("这是有 **事实依据** 的 **深度分析** 段落，涉及 **20 份** 与 **75.8%**。" * 25) + "\n\n"
            "> 金句一。\n\n【此处绘制示意图：证据位置｜开头 → 中间 → 末尾】\n\n"
            "## 第二节\n\n" + ("这是 **第二部分** 关于 **低字面重合** 与 **32K** 的拆解。" * 25) + "\n\n"
            "> 金句二。\n\n【此处绘制图表：对比｜短输入 99.3% vs 32K 69.7%】\n\n"
            "## 第三节\n\n" + ("这是 **第三部分** 关于 **对照实验** 的讨论。" * 25) + "\n\n"
            "> 金句三。\n"
        )

        with (
            patch("core.hotspots.workflow.generate_article", return_value=valid_article),
            patch("core.hotspots.workflow.generate_digest", return_value="冷静摘要"),
            patch("core.hotspots.workflow.process_article_content", return_value=("<h2>OK</h2>", {
                "word_count": 2000, "image_count": 0, "sensitive_words": [], "thumb_id": "thumb-1", "html_bytes": 1024,
            })),
            patch("core.hotspots.workflow._save_publish_result") as mock_save,
            patch("core.hotspots.workflow.publish_article") as mock_publish,
        ):
            _, ok, err = node._publish_single_topic(topic, pub)

        self.assertFalse(ok)
        self.assertIn("正文缺少配图", err)
        mock_publish.assert_not_called()
        mock_save.assert_called_once()
        self.assertEqual(mock_save.call_args.kwargs["status"], "REJECTED")

    def test_per_article_ai_cap_limits_paid_images_to_one_and_renders_html_cards(self):
        import config
        from core.shared import article_photos
        from core.shared.article_utils import process_article_content

        called_keywords = []

        def fake_download(keyword, directory, *, allow_title_card):
            self.assertFalse(allow_title_card)
            called_keywords.append(keyword)
            Path(directory).mkdir(parents=True, exist_ok=True)
            p = Path(directory) / "hero.jpg"
            Image.new("RGB", (900, 500), "white").save(p)
            return str(p)

        article = (
            "## 核心隐喻\n\n正文第一段。\n\n"
            "【此处插入配图：孤立无窗的数据中心外立面】\n\n"
            "## 估值与口径对比\n\n正文第二段。\n\n"
            "【此处插入配图：估值折价对比｜英伟达 8.4x vs AMD 29x】\n\n"
            "## 链路演进\n\n正文第三段。\n\n"
            "【此处插入配图：营收归集链路｜账单地址 → 总部地址 → 最终买家】\n"
        )
        publisher = Mock()
        publisher.upload_news_image.return_value = "https://mmbiz.qpic.cn/hero.jpg"
        publisher.upload_image.return_value = "cover-1"

        with (
            patch.object(config, "MAX_AI_IMAGES_PER_ARTICLE", 1),
            patch.object(article_photos, "find_source_photo", return_value=None),
            patch.object(article_photos, "download_image", side_effect=fake_download),
        ):
            body, stats = process_article_content(article, publisher, cover_title="数据中心暗战")

        # 仅允许第 1 个缺图槽位调用 AI 生图，其余 2 个结构化槽位转零成本 HTML 卡片
        self.assertEqual(called_keywords, ["孤立无窗的数据中心外立面"])
        self.assertEqual(stats["image_count"], 1)
        self.assertIn("英伟达 8.4x", body)
        self.assertIn("AMD 29x", body)
        self.assertIn("对照维度 A", body)
        self.assertIn("01", body)
        self.assertIn("账单地址", body)

    def test_persistent_daily_quota_breaker_and_http_failure_refund(self):
        import config
        from utils import image_handler

        with tempfile.TemporaryDirectory() as tmpdir:
            quota_file = Path(tmpdir) / "ai_image_quota.json"
            fake_resp = {"output": {"choices": [{"message": {"content": [{"image": "https://img.example/x.png"}]}}]}}

            with (
                patch.object(config, "AI_IMAGE_DAILY_LIMIT", 2),
                patch.object(image_handler, "_AI_IMAGE_QUOTA_FILE", quota_file),
                patch.object(image_handler, "_get_qwen_key_pool", return_value=SimpleNamespace(size=1)),
                patch.object(image_handler, "_save_image_from_url", return_value=str(Path(tmpdir) / "ok.png")),
            ):
                image_handler.reset_ai_image_daily_quota()

                # 1. HTTP 500 失败必须退还配额，不得白扣额度
                with patch.object(image_handler, "_qwen_post_with_rotation", return_value=(500, None)):
                    self.assertIsNone(image_handler._try_qwen_image_gen("测试失败退款", tmpdir))
                self.assertEqual(image_handler.get_ai_image_daily_usage()["used"], 0)

                # 2. 连续成功 2 次后触发当日 2 张硬上限熔断
                with patch.object(image_handler, "_qwen_post_with_rotation", return_value=(200, fake_resp)) as mock_post:
                    self.assertIsNotNone(image_handler._try_qwen_image_gen("图一", tmpdir))
                    self.assertIsNotNone(image_handler._try_qwen_image_gen("图二", tmpdir))
                    self.assertEqual(image_handler.get_ai_image_daily_usage()["used"], 2)
                    self.assertTrue(image_handler.is_ai_image_quota_exhausted())
                    # 第 3 次必须被本地成本熔断直接拦截，不再发起 HTTP 请求
                    self.assertIsNone(image_handler._download_free_image("图三", tmpdir))
                    self.assertEqual(mock_post.call_count, 2)

    def test_hotspots_pre_image_critic_rejects_draft_with_zero_image_spend(self):
        from core.hotspots.workflow import ParallelPublishNode
        from core.plugins.base import HotspotItem

        node = ParallelPublishNode()
        pub = Mock()
        pub.access_token = "tok"
        topic = HotspotItem(title="测试低质草稿门禁拦截", url="https://example.com/1")

        with (
            patch("core.hotspots.workflow.generate_article", return_value="## 短\n\n太短了\n\n【此处插入配图：测试】"),
            patch("core.hotspots.workflow.generate_digest", return_value="摘要"),
            patch("core.hotspots.workflow._save_publish_result") as mock_save,
            patch("core.shared.article_photos.prepare_article_photos") as mock_photos,
        ):
            _, ok, err = node._publish_single_topic(topic, pub)

        self.assertFalse(ok)
        self.assertIn("前置质量门禁", err)
        mock_photos.assert_not_called()
        mock_save.assert_called_once()
        self.assertEqual(mock_save.call_args.kwargs["status"], "REJECTED")

    def test_stage3_formatter_and_structure_validator_use_one_hero_and_two_cards(self):
        from core.hotspots import processor

        captured = {}

        def fake_call(prompt, system_content="", **kwargs):
            captured["prompt"] = prompt
            return "a" * 1600

        with patch.object(processor, "call_deepseek_with_retry", side_effect=fake_call):
            processor.format_article_for_wechat("正文内容" * 400, "测试选题")

        self.assertIn("【此处插入配图：", captured["prompt"])
        self.assertIn("【此处绘制图表：", captured["prompt"])
        self.assertIn("阿拉伯数字", captured["prompt"])

        sample = (
            "## 标题一\n\n正文 **加粗1** 与 **加粗2**。\n\n> 金句一。\n\n【此处插入配图：核心物理隐喻】\n\n"
            "## 标题二\n\n正文 **加粗3** 与 **加粗4**。\n\n> 金句二。\n\n【此处绘制图表：对比｜A 8.4x vs B 29x】\n\n"
            "## 标题三\n\n正文 **加粗5** 与 **加粗6**。\n\n> 金句三。\n\n【此处绘制图表：链路｜步骤1 → 步骤2】\n"
        )
        ok, missing = processor.validate_article_structure(sample)
        self.assertTrue(ok, missing)

        two_diagram_sample = (
            "## 标题一\n\n正文 **加粗1** 与 **加粗2**。\n\n> 金句一。\n\n【此处绘制示意图：证据位置｜开头 → 中间 → 末尾】\n\n"
            "## 标题二\n\n正文 **加粗3** 与 **加粗4**。\n\n> 金句二。\n\n【此处绘制图表：长度对比｜短输入 99.3% vs 32K 69.7%】\n\n"
            "## 标题三\n\n正文 **加粗5** 与 **加粗6**。\n\n> 金句三。\n"
        )
        ok_two, missing_two = processor.validate_article_structure(two_diagram_sample)
        self.assertTrue(ok_two, missing_two)
        self.assertEqual(
            processor._auto_add_placeholders(two_diagram_sample, "长上下文测试", min_count=2),
            two_diagram_sample,
        )
        self.assertIn("2 张", captured["prompt"])
        self.assertIn("第 3 张", captured["prompt"])


class TestGeminiImageProvider(unittest.TestCase):
    def _make_jpeg_b64(self, size=(64, 36), color="indigo"):
        import base64
        from io import BytesIO

        buf = BytesIO()
        Image.new("RGB", size, color).save(buf, format="JPEG")
        return base64.b64encode(buf.getvalue()).decode("ascii")

    def test_gemini_payload_headers_and_aspect_ratios(self):
        import requests
        import config
        from utils import image_handler
        from utils.key_pool import ApiKeyPool, RateLimiter
        from threading import Semaphore

        b64_img = self._make_jpeg_b64()
        captured_calls = []

        def fake_post(url, headers=None, json=None, timeout=None):
            captured_calls.append({"url": url, "headers": dict(headers or {}), "json": dict(json or {}), "timeout": timeout})
            resp = Mock()
            resp.status_code = 200
            resp.json.return_value = {
                "steps": [
                    {
                        "type": "model_output",
                        "content": [{"type": "image", "data": b64_img, "mime_type": "image/jpeg"}],
                    }
                ]
            }
            return resp

        with tempfile.TemporaryDirectory() as tmpdir:
            quota_file = Path(tmpdir) / "quota.json"
            with (
                patch.object(config, "IMAGE_PROVIDER", "auto"),
                patch.object(config, "IMAGE_GEN_MODEL", "gemini-nano-banana-2.1"),
                patch.object(config, "GEMINI_IMAGE_SERVICE_URL", ""),
                patch.object(config, "GEMINI_API_BASE", "https://image-proxy.example.com/"),
                patch.object(config, "GEMINI_PROXY_TOKEN", "proxy-secret-token"),
                patch.object(config, "GEMINI_IMAGE_SIZE", "1K"),
                patch.object(config, "GEMINI_IMAGE_BODY_ASPECT_RATIO", "16:9"),
                patch.object(config, "GEMINI_IMAGE_COVER_ASPECT_RATIO", "21:9"),
                patch.object(config, "GEMINI_IMAGE_THINKING_LEVEL", "minimal"),
                patch.object(config, "AI_IMAGE_DAILY_LIMIT", 6),
                patch.object(image_handler, "_AI_IMAGE_QUOTA_FILE", quota_file),
                patch.object(image_handler, "_get_gemini_key_pool", return_value=ApiKeyPool(["gem-key-1234"])),
                patch.object(image_handler, "_ai_image_limiter", RateLimiter(0)),
                patch.object(image_handler, "_ai_image_sem", Semaphore(1)),
                patch.object(requests, "post", side_effect=fake_post),
            ):
                image_handler.reset_ai_image_daily_quota()
                body_path = image_handler._try_gemini_image_gen("玻璃天平隐喻", tmpdir, purpose="body")
                cover_path = image_handler._try_gemini_image_gen("玻璃天平隐喻", tmpdir, purpose="cover")

            self.assertIsNotNone(body_path)
            self.assertTrue(Path(body_path).exists())
            self.assertIsNotNone(cover_path)
            self.assertTrue(Path(cover_path).exists())

        self.assertEqual(len(captured_calls), 2)
        body_req, cover_req = captured_calls
        self.assertEqual(body_req["url"], "https://image-proxy.example.com/v1beta/interactions")
        self.assertEqual(body_req["headers"]["Api-Revision"], "2026-05-20")
        self.assertEqual(body_req["headers"]["x-goog-api-key"], "gem-key-1234")
        self.assertEqual(body_req["headers"]["X-Proxy-Token"], "proxy-secret-token")
        self.assertEqual(body_req["json"]["model"], "gemini-nano-banana-2.1")
        self.assertEqual(
            body_req["json"]["response_format"],
            {"type": "image", "mime_type": "image/jpeg", "aspect_ratio": "16:9", "image_size": "1K"},
        )
        self.assertEqual(body_req["json"]["generation_config"], {"thinking_level": "minimal"})
        self.assertEqual(
            cover_req["json"]["response_format"],
            {"type": "image", "mime_type": "image/jpeg", "aspect_ratio": "21:9", "image_size": "1K"},
        )

    def test_gemini_response_parser_supports_all_schemas_and_rejects_corrupt_bytes(self):
        import base64
        from utils import image_handler

        b64_img = self._make_jpeg_b64()
        with tempfile.TemporaryDirectory() as tmpdir:
            p1 = image_handler._parse_gemini_image_response(
                {"steps": [{"content": [{"type": "text", "text": "ok"}, {"type": "image", "data": b64_img}]}]},
                tmpdir,
                "steps",
            )
            p2 = image_handler._parse_gemini_image_response(
                {"outputs": [{"type": "image", "data": b64_img}]},
                tmpdir,
                "outputs",
            )
            p3 = image_handler._parse_gemini_image_response(
                {"output_image": {"data": f"data:image/jpeg;base64,{b64_img}"}},
                tmpdir,
                "direct",
            )
            bad_b64 = base64.b64encode(b"not-an-image-at-all" * 40).decode("ascii")
            p_bad = image_handler._parse_gemini_image_response(
                {"output_image": {"data": bad_b64}},
                tmpdir,
                "bad",
            )
            self.assertIsNotNone(p1)
            self.assertIsNotNone(p2)
            self.assertIsNotNone(p3)
            self.assertIsNone(p_bad)

    def test_gemini_failure_refunds_quota_and_falls_back_to_qwen(self):
        import requests
        import config
        from utils import image_handler
        from utils.key_pool import ApiKeyPool, RateLimiter
        from threading import Semaphore

        b64_img = self._make_jpeg_b64()
        with tempfile.TemporaryDirectory() as tmpdir:
            quota_file = Path(tmpdir) / "quota.json"
            qwen_out = Path(tmpdir) / "qwen_fallback.jpg"
            Image.new("RGB", (64, 36), "teal").save(qwen_out)
            qwen_resp = {"output": {"choices": [{"message": {"content": [{"image": f"data:image/jpeg;base64,{b64_img}"}]}}]}}

            with (
                patch.object(config, "IMAGE_PROVIDER", "auto"),
                patch.object(config, "IMAGE_GEN_MODEL", "gemini-nano-banana-2.1"),
                patch.object(config, "GEMINI_IMAGE_SERVICE_URL", ""),
                patch.object(config, "GEMINI_IMAGE_FALLBACK_TO_QWEN", True),
                patch.object(config, "AI_IMAGE_DAILY_LIMIT", 6),
                patch.object(image_handler, "_AI_IMAGE_QUOTA_FILE", quota_file),
                patch.object(image_handler, "_get_gemini_key_pool", return_value=ApiKeyPool(["gem-1"])),
                patch.object(image_handler, "_get_qwen_key_pool", return_value=ApiKeyPool(["qwen-1"])),
                patch.object(image_handler, "_ai_image_limiter", RateLimiter(0)),
                patch.object(image_handler, "_ai_image_sem", Semaphore(1)),
                patch.object(image_handler, "_image_sources_status", {
                    "gemini": {"status": True, "last_check": 0},
                    "qwen": {"status": True, "last_check": 0},
                }),
                patch.object(requests, "post", return_value=Mock(status_code=503, text="upstream down")),
                patch.object(image_handler, "_qwen_post_with_rotation", return_value=(200, qwen_resp)) as mock_qwen_post,
                patch("core.shared.runtime.cancel_event.wait", return_value=False),
            ):
                image_handler.reset_ai_image_daily_quota()
                result = image_handler._download_free_image("算力边界", tmpdir, purpose="body", max_retries=2)
                usage = image_handler.get_ai_image_daily_usage()

            self.assertIsNotNone(result)
            self.assertTrue(Path(result).exists())
            mock_qwen_post.assert_called_once()
            # 2 次 Gemini 503 失败均全额退还配额，最终仅 Qwen 成功消耗 1 次
            self.assertEqual(usage["used"], 1)

    def test_redraw_reference_image_falls_back_to_qwen(self):
        import config
        from utils import image_handler

        with tempfile.TemporaryDirectory() as tmpdir:
            ref = Path(tmpdir) / "ref.jpg"
            Image.new("RGB", (64, 36), "gray").save(ref)
            with (
                patch.object(config, "IMAGE_PROVIDER", "auto"),
                patch.object(config, "IMAGE_GEN_MODEL", "gemini-nano-banana-2.1"),
                patch.object(config, "GEMINI_IMAGE_SERVICE_URL", ""),
                patch.object(config, "GEMINI_IMAGE_FALLBACK_TO_QWEN", True),
                patch.object(image_handler, "_get_gemini_key_pool", return_value=SimpleNamespace(size=1)),
                patch.object(image_handler, "_get_qwen_key_pool", return_value=SimpleNamespace(size=1)),
                patch.object(image_handler, "_try_gemini_image_redraw", return_value=None) as mock_gem_redraw,
                patch.object(image_handler, "_try_qwen_image_redraw", return_value=str(ref)) as mock_qwen_redraw,
            ):
                out = image_handler.redraw_reference_image(str(ref), "重绘", tmpdir)

            self.assertEqual(out, str(ref))
            mock_gem_redraw.assert_called_once()
            mock_qwen_redraw.assert_called_once()

    def test_api_config_masks_gemini_secrets_and_hot_reloads_model(self):
        import os
        import config
        import webui
        from utils import image_handler

        config_keys = (
            "WECHAT_APP_ID", "WECHAT_APP_SECRET", "LLM_API_KEY", "LLM_API_KEYS",
            "DASHSCOPE_API_KEY", "DASHSCOPE_API_KEYS", "QWEN_IMAGE_API_KEY",
            "GEMINI_API_KEY", "GEMINI_API_KEYS", "GEMINI_API_BASE",
            "GEMINI_IMAGE_SERVICE_URL", "GEMINI_PROXY_TOKEN", "GEMINI_IMAGE_MODEL",
            "GEMINI_IMAGE_SIZE", "IMAGE_PROVIDER", "IMAGE_GEN_MODEL",
            "QWEN_IMAGE_MODEL", "QWEN_VL_MODEL", "QWEN_IMAGE_REDRAW_MODEL",
            "QYWECHAT_WEBHOOK", "LLM_MODEL", "LLM_BASE_URL", "ENABLE_FACT_SEARCH",
            "DIAGRAM_PARALLEL_WORKERS", "MAX_TOPICS_PER_RUN",
            "MAX_AI_IMAGES_PER_ARTICLE", "AI_IMAGE_DAILY_LIMIT", "QWEN_IMAGE_DAILY_LIMIT",
            "BRAND_NAME", "ARTICLE_AUTHOR", "GITHUB_TOKEN",
        )
        orig_env = dict(os.environ)
        orig_cfg = {k: getattr(config, k) for k in config_keys if hasattr(config, k)}

        with tempfile.TemporaryDirectory() as tmpdir:
            orig_cwd = os.getcwd()
            os.chdir(tmpdir)
            try:
                Path(".env").write_text(
                    "GEMINI_API_KEY=AIzaSySecretKey9999\n"
                    "GEMINI_PROXY_TOKEN=superproxysecret7777\n"
                    "IMAGE_GEN_MODEL=gemini-nano-banana-2.1\n",
                    encoding="utf-8",
                )
                with patch.object(webui, "CLOUD_MODE", False):
                    webui.app.config["TESTING"] = True
                    client = webui.app.test_client()

                    get_res = client.get("/api/config")
                    self.assertEqual(get_res.status_code, 200)
                    payload = get_res.get_json()
                    self.assertEqual(payload["MAX_AI_IMAGES_PER_ARTICLE"], "4")
                    self.assertEqual(payload["AI_IMAGE_DAILY_LIMIT"], "6")
                    self.assertNotIn("QWEN_IMAGE_DAILY_LIMIT", payload)
                    self.assertIn("****", payload["GEMINI_API_KEY"])
                    self.assertTrue(payload["GEMINI_API_KEY"].endswith("9999"))
                    self.assertIn("****", payload["GEMINI_PROXY_TOKEN"])
                    self.assertTrue(payload["GEMINI_PROXY_TOKEN"].endswith("7777"))

                    post_res = client.post(
                        "/api/config",
                        json={
                            "IMAGE_GEN_MODEL": "gemini-3-pro-image",
                            "GEMINI_API_KEY": "****9999",
                            "GEMINI_PROXY_TOKEN": "****7777",
                            "GEMINI_IMAGE_SIZE": "2k",
                            "IMAGE_PROVIDER": "gemini",
                            "AI_IMAGE_DAILY_LIMIT": "9",
                        },
                    )
                    self.assertEqual(post_res.status_code, 200)
                    self.assertEqual(config.IMAGE_GEN_MODEL, "gemini-3-pro-image")
                    self.assertEqual(config.GEMINI_IMAGE_SIZE, "2K")
                    self.assertEqual(config.IMAGE_PROVIDER, "gemini")
                    self.assertEqual(config.GEMINI_API_KEY, "AIzaSySecretKey9999")
                    self.assertEqual(config.GEMINI_PROXY_TOKEN, "superproxysecret7777")
                    self.assertEqual(config.AI_IMAGE_DAILY_LIMIT, 9)
                    self.assertEqual(config.QWEN_IMAGE_DAILY_LIMIT, 9)
                    # 向后兼容：旧客户端仅传 QWEN_IMAGE_DAILY_LIMIT 时也同步更新统一上限
                    legacy_post = client.post("/api/config", json={"QWEN_IMAGE_DAILY_LIMIT": "7"})
                    self.assertEqual(legacy_post.status_code, 200)
                    self.assertEqual(config.AI_IMAGE_DAILY_LIMIT, 7)
                    self.assertEqual(client.get("/api/config").get_json()["AI_IMAGE_DAILY_LIMIT"], "7")
            finally:
                os.chdir(orig_cwd)
                os.environ.clear()
                os.environ.update(orig_env)
                for k, v in orig_cfg.items():
                    setattr(config, k, v)
                image_handler.reset_gemini_key_pool()
                image_handler.reset_qwen_key_pool()

    def test_private_image_service_mode_sends_zero_google_key_and_saves_binary_jpeg(self):
        from io import BytesIO
        import requests
        import config
        from utils import image_handler
        from utils.key_pool import ApiKeyPool, RateLimiter
        from threading import Semaphore

        buf = BytesIO()
        Image.new("RGB", (1376, 768), "navy").save(buf, format="JPEG")
        jpeg_bytes = buf.getvalue()
        calls = []

        def fake_post(url, headers=None, json=None, timeout=None):
            calls.append({"url": url, "headers": dict(headers or {}), "json": dict(json or {})})
            resp = Mock()
            resp.status_code = 200
            resp.headers = {"Content-Type": "image/jpeg"}
            resp.content = jpeg_bytes
            return resp

        with tempfile.TemporaryDirectory() as tmpdir:
            quota_file = Path(tmpdir) / "quota.json"
            with (
                patch.object(config, "IMAGE_PROVIDER", "auto"),
                patch.object(config, "IMAGE_GEN_MODEL", "gemini-nano-banana-2.1"),
                patch.object(config, "GEMINI_IMAGE_SERVICE_URL", "https://image-proxy.example.com/api/generate"),
                patch.object(config, "GEMINI_PROXY_TOKEN", "edge-token-only"),
                patch.object(config, "GEMINI_IMAGE_SIZE", "1K"),
                patch.object(config, "AI_IMAGE_DAILY_LIMIT", 6),
                patch.object(image_handler, "_AI_IMAGE_QUOTA_FILE", quota_file),
                patch.object(image_handler, "_get_gemini_key_pool", return_value=ApiKeyPool([])),
                patch.object(image_handler, "_ai_image_limiter", RateLimiter(0)),
                patch.object(image_handler, "_ai_image_sem", Semaphore(1)),
                patch.object(requests, "post", side_effect=fake_post),
            ):
                image_handler.reset_ai_image_daily_quota()
                body_path = image_handler._try_gemini_image_gen("磨砂玻璃天平", tmpdir, purpose="body")
                cover_path = image_handler._try_gemini_image_gen("磨砂玻璃天平", tmpdir, purpose="cover")

            self.assertIsNotNone(body_path)
            self.assertIsNotNone(cover_path)
            with Image.open(body_path) as img:
                self.assertEqual(img.size, (1376, 768))

        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[0]["url"], "https://image-proxy.example.com/api/generate")
        self.assertEqual(calls[0]["headers"].get("X-Proxy-Token"), "edge-token-only")
        self.assertNotIn("x-goog-api-key", {k.lower() for k in calls[0]["headers"]})
        self.assertEqual(calls[0]["json"]["aspect_ratio"], "16:9")
        self.assertEqual(calls[1]["json"]["aspect_ratio"], "21:9")

    def test_private_image_service_503_refunds_quota_and_falls_back_to_qwen(self):
        from io import BytesIO
        import requests
        import config
        from utils import image_handler
        from utils.key_pool import ApiKeyPool, RateLimiter
        from threading import Semaphore

        buf = BytesIO()
        Image.new("RGB", (64, 36), "teal").save(buf, format="JPEG")
        qwen_resp = {"output": {"choices": [{"message": {"content": [{"image": "data:image/jpeg;base64," + __import__("base64").b64encode(buf.getvalue()).decode("ascii")}]}}]}}

        with tempfile.TemporaryDirectory() as tmpdir:
            quota_file = Path(tmpdir) / "quota.json"
            with (
                patch.object(config, "IMAGE_PROVIDER", "auto"),
                patch.object(config, "IMAGE_GEN_MODEL", "gemini-nano-banana-2.1"),
                patch.object(config, "GEMINI_IMAGE_SERVICE_URL", "https://image-proxy.example.com/api/generate"),
                patch.object(config, "GEMINI_PROXY_TOKEN", "edge-token-only"),
                patch.object(config, "GEMINI_IMAGE_FALLBACK_TO_QWEN", True),
                patch.object(config, "AI_IMAGE_DAILY_LIMIT", 6),
                patch.object(image_handler, "_AI_IMAGE_QUOTA_FILE", quota_file),
                patch.object(image_handler, "_get_gemini_key_pool", return_value=ApiKeyPool([])),
                patch.object(image_handler, "_get_qwen_key_pool", return_value=ApiKeyPool(["qwen-1"])),
                patch.object(image_handler, "_ai_image_limiter", RateLimiter(0)),
                patch.object(image_handler, "_ai_image_sem", Semaphore(1)),
                patch.object(image_handler, "_image_sources_status", {
                    "gemini": {"status": True, "last_check": 0},
                    "qwen": {"status": True, "last_check": 0},
                }),
                patch.object(requests, "post", return_value=Mock(status_code=503, headers={"Content-Type": "application/json"}, content=b'{"error":"down"}')),
                patch.object(image_handler, "_qwen_post_with_rotation", return_value=(200, qwen_resp)) as mock_qwen,
                patch("core.shared.runtime.cancel_event.wait", return_value=False),
            ):
                image_handler.reset_ai_image_daily_quota()
                result = image_handler._download_free_image("私有服务降级", tmpdir, purpose="body", max_retries=2)
                usage = image_handler.get_ai_image_daily_usage()

            self.assertIsNotNone(result)
            self.assertTrue(Path(result).exists())
            mock_qwen.assert_called_once()
            self.assertEqual(usage["used"], 1)

    def test_private_image_service_redraw_converts_webp_to_jpeg(self):
        import base64
        from io import BytesIO
        import requests
        import config
        from utils import image_handler
        from utils.key_pool import ApiKeyPool, RateLimiter
        from threading import Semaphore

        out_buf = BytesIO()
        Image.new("RGB", (1376, 768), (100, 116, 139)).save(out_buf, format="JPEG")
        calls = []

        def fake_post(url, headers=None, json=None, timeout=None):
            calls.append({"url": url, "headers": dict(headers or {}), "json": dict(json or {})})
            resp = Mock()
            resp.status_code = 200
            resp.headers = {"Content-Type": "image/jpeg"}
            resp.content = out_buf.getvalue()
            return resp

        with tempfile.TemporaryDirectory() as tmpdir:
            webp_path = Path(tmpdir) / "wechat_ref.webp"
            Image.new("RGBA", (120, 80), (40, 80, 120, 200)).save(webp_path, format="WEBP")
            quota_file = Path(tmpdir) / "quota.json"
            with (
                patch.object(config, "IMAGE_PROVIDER", "auto"),
                patch.object(config, "IMAGE_GEN_MODEL", "gemini-nano-banana-2.1"),
                patch.object(config, "GEMINI_IMAGE_SERVICE_URL", "https://image-proxy.example.com/api/generate"),
                patch.object(config, "GEMINI_PROXY_TOKEN", "edge-token-only"),
                patch.object(config, "AI_IMAGE_DAILY_LIMIT", 6),
                patch.object(image_handler, "_AI_IMAGE_QUOTA_FILE", quota_file),
                patch.object(image_handler, "_get_gemini_key_pool", return_value=ApiKeyPool([])),
                patch.object(image_handler, "_ai_image_limiter", RateLimiter(0)),
                patch.object(image_handler, "_ai_image_sem", Semaphore(1)),
                patch.object(requests, "post", side_effect=fake_post),
            ):
                image_handler.reset_ai_image_daily_quota()
                out = image_handler._try_gemini_image_redraw(str(webp_path), "重绘", tmpdir)

            self.assertIsNotNone(out)
            self.assertTrue(Path(out).exists())

        self.assertEqual(len(calls), 1)
        self.assertNotIn("x-goog-api-key", {k.lower() for k in calls[0]["headers"]})
        ref_obj = calls[0]["json"]["reference_image"]
        self.assertEqual(ref_obj["mime_type"], "image/jpeg")
        decoded = base64.b64decode(ref_obj["data"])
        with Image.open(BytesIO(decoded)) as ref_img:
            self.assertEqual(ref_img.format, "JPEG")
            self.assertEqual(ref_img.size, (120, 80))

    def test_api_config_blocks_ssrf_and_non_https_gemini_urls(self):
        import os
        import config
        import webui
        from utils import image_handler

        orig_env = dict(os.environ)
        orig_url = getattr(config, "GEMINI_IMAGE_SERVICE_URL", "")
        orig_base = getattr(config, "GEMINI_API_BASE", "")

        with tempfile.TemporaryDirectory() as tmpdir:
            orig_cwd = os.getcwd()
            os.chdir(tmpdir)
            try:
                Path(".env").write_text(
                    "GEMINI_IMAGE_SERVICE_URL=https://image-proxy.example.com/api/generate\n"
                    "GEMINI_API_BASE=https://generativelanguage.googleapis.com\n",
                    encoding="utf-8",
                )
                with patch.object(webui, "CLOUD_MODE", False):
                    webui.app.config["TESTING"] = True
                    client = webui.app.test_client()

                    for bad_url in (
                        "http://127.0.0.1:5000/api/config",
                        "https://169.254.169.254/latest/meta-data/",
                        "https://100.100.100.200/latest/meta-data/",
                        "http://image-proxy.example.com/api/generate",
                    ):
                        r1 = client.post("/api/config", json={"GEMINI_IMAGE_SERVICE_URL": bad_url})
                        self.assertEqual(r1.status_code, 400, f"Service URL not blocked: {bad_url}")
                        r2 = client.post("/api/config", json={"GEMINI_API_BASE": bad_url})
                        self.assertEqual(r2.status_code, 400, f"API base not blocked: {bad_url}")

                    env_content = Path(".env").read_text(encoding="utf-8")
                    self.assertIn("https://image-proxy.example.com/api/generate", env_content)
                    self.assertNotIn("169.254.169.254", env_content)
            finally:
                os.chdir(orig_cwd)
                os.environ.clear()
                os.environ.update(orig_env)
                config.GEMINI_IMAGE_SERVICE_URL = orig_url
                config.GEMINI_API_BASE = orig_base
                image_handler.reset_gemini_key_pool()
                image_handler.reset_qwen_key_pool()

    def test_image_gen_model_routing_sd_local_qwen_pro_lite_thinking_and_sd_status(self):
        import requests
        import config
        import webui
        from utils import image_handler, image_prompt_gen
        from utils.key_pool import ApiKeyPool, RateLimiter
        from threading import Semaphore

        # 1. sd-local skips cloud Gemini/Qwen
        with tempfile.TemporaryDirectory() as tmpdir:
            with (
                patch.object(config, "IMAGE_PROVIDER", "auto"),
                patch.object(config, "IMAGE_GEN_MODEL", "sd-local"),
                patch.object(config, "GEMINI_IMAGE_SERVICE_URL", "https://image-proxy.example.com/api/generate"),
                patch.object(image_handler, "_get_qwen_key_pool", return_value=ApiKeyPool(["qwen-1"])),
                patch.object(image_handler, "_try_gemini_image_gen") as mock_gem,
                patch.object(image_handler, "_try_qwen_image_gen") as mock_qwen,
            ):
                self.assertIsNone(image_handler._download_free_image("路由测试", tmpdir))
                mock_gem.assert_not_called()
                mock_qwen.assert_not_called()

        # 2. qwen-image-3.0-pro selects qwen-image-3.0-pro even when QWEN_IMAGE_MODEL=qwen-image-3.0
        with tempfile.TemporaryDirectory() as tmpdir:
            quota_file = Path(tmpdir) / "quota.json"
            with (
                patch.object(config, "IMAGE_GEN_MODEL", "qwen-image-3.0-pro"),
                patch.object(config, "QWEN_IMAGE_MODEL", "qwen-image-3.0"),
                patch.object(config, "AI_IMAGE_DAILY_LIMIT", 6),
                patch.object(image_handler, "_AI_IMAGE_QUOTA_FILE", quota_file),
                patch.object(image_handler, "_qwen_post_with_rotation", return_value=(500, None)) as mock_qpost,
            ):
                image_handler.reset_ai_image_daily_quota()
                image_handler._try_qwen_image_gen("千问Pro路由", tmpdir)
            self.assertEqual(mock_qpost.call_args.args[1]["model"], "qwen-image-3.0-pro")

        # 3. gemini-3.1-flash-lite-image normalizes thinking_level "medium" -> "minimal"
        self.assertEqual(
            image_handler._normalize_gemini_thinking_level("gemini-3.1-flash-lite-image", "medium"),
            "minimal",
        )
        self.assertEqual(
            image_handler._normalize_gemini_thinking_level("gemini-nano-banana-2.1", "medium"),
            "medium",
        )

        # 4. image_prompt_gen dynamically reads config.IMAGE_GEN_MODEL
        captured = {}
        with (
            patch.object(config, "IMAGE_GEN_MODEL", "gemini-3-pro-image"),
            patch.object(image_prompt_gen, "call_deepseek_with_retry", side_effect=lambda p, **kw: captured.setdefault("prompt", p) and "[]"),
        ):
            image_prompt_gen.generate_image_prompts("测试动态模型", ["算力芯片"])
        self.assertIn("gemini-3-pro-image", captured["prompt"])

        # 5. GET /api/system/sd_status reports cloud_ready, provider, active_model, and daily_usage
        with (
            patch.object(webui, "CLOUD_MODE", False),
            patch.object(config, "IMAGE_PROVIDER", "auto"),
            patch.object(config, "IMAGE_GEN_MODEL", "gemini-nano-banana-2.1"),
            patch.object(config, "GEMINI_IMAGE_SERVICE_URL", "https://image-proxy.example.com/api/generate"),
            patch.object(image_handler, "get_sd_api_url", return_value=None),
            patch.object(image_handler, "get_ai_image_daily_usage", return_value={"date": "2026-11-26", "used": 1, "limit": 6, "remaining": 5}),
        ):
            webui.app.config["TESTING"] = True
            client = webui.app.test_client()
            res = client.get("/api/system/sd_status")
            self.assertEqual(res.status_code, 200)
            body = res.get_json()
            self.assertTrue(body["cloud_ready"])
            self.assertEqual(body["provider"], "gemini")
            self.assertEqual(body["active_model"], "gemini-nano-banana-2.1")
            self.assertEqual(body["daily_usage"]["used"], 1)

    def test_unified_ai_image_names_and_legacy_quota_migration(self):
        import json
        import os
        import config
        from utils import image_handler

        self.assertEqual(config.AI_IMAGE_DAILY_LIMIT, config.QWEN_IMAGE_DAILY_LIMIT)
        self.assertEqual(config.AI_IMAGE_MIN_INTERVAL, config.QWEN_IMAGE_MIN_INTERVAL)
        self.assertEqual(config.AI_IMAGE_MAX_CONCURRENCY, config.QWEN_IMAGE_MAX_CONCURRENCY)
        self.assertIs(image_handler.get_ai_image_daily_usage, image_handler.get_qwen_daily_usage)
        self.assertIs(image_handler.reset_ai_image_daily_quota, image_handler.reset_qwen_daily_quota)
        self.assertIs(image_handler.is_ai_image_quota_exhausted, image_handler.is_qwen_quota_exhausted)
        self.assertIs(image_handler.ai_prompt_context, image_handler.qwen_prompt_context)

        with tempfile.TemporaryDirectory() as tmpdir:
            orig_cwd = os.getcwd()
            os.chdir(tmpdir)
            try:
                Path("data").mkdir(parents=True, exist_ok=True)
                today = image_handler._today_str()
                legacy_file = Path("data") / "qwen_image_quota.json"
                new_file = Path("data") / "ai_image_quota.json"
                legacy_file.write_text(json.dumps({"date": today, "count": 4}), encoding="utf-8")

                with patch.dict(os.environ, {}, clear=False), patch.object(config, "AI_IMAGE_DAILY_LIMIT", 6):
                    os.environ.pop("PYTEST_CURRENT_TEST", None)
                    self.assertEqual(image_handler.get_ai_image_daily_usage()["used"], 4)
                    self.assertTrue(image_handler._reserve_ai_image_daily_quota(1))
                    self.assertTrue(new_file.exists())
                    self.assertEqual(json.loads(new_file.read_text(encoding="utf-8"))["count"], 5)
            finally:
                os.chdir(orig_cwd)

    def test_ai_image_llm_prompt_toggle_and_legacy_fallback(self):
        import os
        import config
        from utils import image_handler

        with patch.dict(os.environ, {}, clear=False), patch.object(config, "LLM_API_KEY", "sk-test"):
            os.environ.pop("PYTEST_CURRENT_TEST", None)
            os.environ.pop("AI_IMAGE_LLM_PROMPT", None)
            os.environ.pop("QWEN_IMAGE_LLM_PROMPT", None)
            self.assertTrue(image_handler._can_use_llm_prompt_director())

            os.environ["AI_IMAGE_LLM_PROMPT"] = "0"
            self.assertFalse(image_handler._can_use_llm_prompt_director())

            os.environ["AI_IMAGE_LLM_PROMPT"] = "1"
            os.environ["QWEN_IMAGE_LLM_PROMPT"] = "0"
            self.assertTrue(image_handler._can_use_llm_prompt_director())

            os.environ.pop("AI_IMAGE_LLM_PROMPT", None)
            self.assertFalse(image_handler._can_use_llm_prompt_director())


if __name__ == "__main__":
    unittest.main()

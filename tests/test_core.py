import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import requests

from src import llm_router, product_factory, publisher, seo_planner, video_factory
from scripts.update_memory import update_memory
from vedika.voice_call import report_text


class RouterTests(unittest.TestCase):
    def test_text_router_falls_through_to_next_configured_key(self):
        providers = (("groq", "first"), ("gemini", "second"))
        with (
            patch.object(llm_router, "_TEXT_PROVIDERS", providers),
            patch.object(llm_router.time, "time", return_value=0),
            patch.object(
                llm_router,
                "_post_chat",
                side_effect=[requests.HTTPError("rate limited"), "success"],
            ) as request,
        ):
            self.assertEqual(llm_router.generate_text("prompt"), "success")
        self.assertEqual([call.args[0] for call in request.call_args_list], ["groq", "gemini"])

    def test_text_router_reports_missing_keys(self):
        with patch.object(llm_router, "_TEXT_PROVIDERS", ()):
            with self.assertRaisesRegex(RuntimeError, "No text provider key"):
                llm_router.generate_text("prompt")

    def test_image_router_tries_every_model_and_token_pair(self):
        response = unittest.mock.Mock()
        response.headers = {"content-type": "image/png"}
        response.content = b"image"
        response.raise_for_status.return_value = None
        with (
            patch.object(llm_router, "_IMAGE_TOKENS", ("token-1", "token-2")),
            patch.dict(os.environ, {"HF_IMAGE_MODEL": "model-a"}),
            patch.object(llm_router.requests, "post", return_value=response) as post,
            patch("builtins.open", unittest.mock.mock_open()) as open_file,
        ):
            result = llm_router.generate_image("prompt", "cover.png")
        self.assertEqual(result, "cover.png")
        self.assertEqual(post.call_count, 1)
        open_file.assert_called_once_with("cover.png", "wb")

    def test_image_router_uses_second_token_after_first_token_fails(self):
        failed_response = unittest.mock.Mock()
        failed_response.raise_for_status.side_effect = requests.HTTPError(
            response=unittest.mock.Mock(status_code=503)
        )
        successful_response = unittest.mock.Mock()
        successful_response.headers = {"content-type": "image/png"}
        successful_response.content = b"image"
        successful_response.raise_for_status.return_value = None
        with (
            patch.object(llm_router, "_IMAGE_TOKENS", ("token-1", "token-2")),
            patch.dict(os.environ, {"HF_IMAGE_MODEL": "model-a"}),
            patch.object(
                llm_router.requests,
                "post",
                side_effect=[failed_response, successful_response],
            ) as post,
            patch("builtins.open", unittest.mock.mock_open()),
        ):
            self.assertEqual(llm_router.generate_image("prompt", "cover.png"), "cover.png")
        self.assertEqual(post.call_count, 2)
        self.assertEqual(post.call_args_list[1].kwargs["headers"]["Authorization"], "Bearer token-2")


class PipelineGuardTests(unittest.TestCase):
    def test_publisher_does_not_publish_without_opt_in(self):
        with patch.dict(os.environ, {"PUBLISH_ENABLED": "false"}):
            self.assertEqual(publisher.publish(), [])

    def test_planner_and_product_have_no_key_fallback(self):
        with patch.object(llm_router, "_TEXT_PROVIDERS", ()):
            with patch.object(seo_planner, "trend_topics", return_value=["small business planning"]):
                metadata = seo_planner.plan()
            kit = product_factory._product_content(metadata["topic"])
        self.assertEqual(metadata["topic"], "small business planning")
        self.assertEqual(len(kit["checklist"]), 5)
        self.assertEqual(len(kit["seven_day_plan"]), 7)

    def test_publisher_maps_each_instagram_page_to_its_own_video_and_metadata(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            environment = {
                "PUBLISH_ENABLED": "true",
                "YT_CLIENT_SECRET_JSON": "{}",
                "YT_TOKEN_JSON": "{}",
                "META_ACCESS_TOKEN": "test-token",
                "FB_PAGE_ID": "fb-id",
                "IG_PAGE_1_ID": "ig-main-id",
                "IG_PAGE_2_ID": "ig-second-id",
                "IG_PRODUCT_PAGE_ID": "ig-product-id",
                "VIDEO_PUBLIC_URL_MAIN": "https://cdn.example/main.mp4",
                "VIDEO_PUBLIC_URL_SECOND": "https://cdn.example/second.mp4",
                "VIDEO_PUBLIC_URL_PRODUCT": "https://cdn.example/product.mp4",
            }
            for variant in ("main", "second", "product"):
                video = root / variant / "content.mp4"
                video.parent.mkdir(parents=True)
                video.write_bytes(b"mp4")
                (video.parent / "plan.json").write_text(
                    json.dumps({"title": variant, "description": variant, "tags": []}),
                    encoding="utf-8",
                )
                environment[f"VIDEO_PATH_{variant.upper()}"] = str(video)
                environment[f"CONTENT_METADATA_{variant.upper()}"] = str(video.parent / "plan.json")

            instagram_calls = []

            def record_instagram(account, page_id, caption, media_url):
                instagram_calls.append((account, page_id, caption, media_url))
                return {"channel": account, "status": "published"}

            with (
                patch.dict(os.environ, environment, clear=True),
                patch.object(publisher, "_publish_youtube", return_value={"status": "published"}),
                patch.object(publisher, "_publish_facebook", return_value={"status": "published"}),
                patch.object(publisher, "_publish_instagram", side_effect=record_instagram),
            ):
                result = publisher.publish()

        self.assertEqual(len(result), 5)
        self.assertEqual(
            [(call[0], call[1], call[3]) for call in instagram_calls],
            [
                ("instagram_main", "ig-main-id", environment["VIDEO_PUBLIC_URL_MAIN"]),
                ("instagram_second_niche", "ig-second-id", environment["VIDEO_PUBLIC_URL_SECOND"]),
                ("instagram_product_store", "ig-product-id", environment["VIDEO_PUBLIC_URL_PRODUCT"]),
            ],
        )
        self.assertIn("main", instagram_calls[0][2])
        self.assertIn("second", instagram_calls[1][2])
        self.assertIn("product", instagram_calls[2][2])

    def test_memory_update_initializes_files_and_next_topic_queue(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            plan = root / "plan.json"
            plan.write_text(
                json.dumps({"topic": " Main topic ", "next_topics": ["Next topic"]}),
                encoding="utf-8",
            )
            soul = root / "SOUL.md"
            soul.write_text("Transparent persona", encoding="utf-8")
            update_memory(root / "memory", plan, None, soul)
            memory = root / "memory"
            self.assertTrue((memory / "skill.md").is_file())
            self.assertEqual((memory / "vedikapersona.md").read_text(encoding="utf-8"), "Transparent persona")
            self.assertIn("Main topic", (memory / "vedikamemory.md").read_text(encoding="utf-8"))
            queue = json.loads((memory / "next_topics.json").read_text(encoding="utf-8"))
            self.assertEqual(queue["topics"], ["Next topic"])

    def test_publisher_maps_six_daily_account_variants(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            variants = (
                "youtube_first", "youtube_second", "instagram_first",
                "instagram_second", "facebook_first", "facebook_second",
            )
            environment = {
                "PUBLISH_ENABLED": "true",
                "YT_CLIENT_SECRET_JSON": "{}",
                "YT_TOKEN_JSON": "{}",
                "META_ACCESS_TOKEN": "test-token",
                "FB_PAGE_ID": "fb-id",
                "IG_PAGE_1_ID": "ig-id",
                "VIDEO_PUBLIC_URL_INSTAGRAM_FIRST": "https://cdn.example/ig1.mp4",
                "VIDEO_PUBLIC_URL_INSTAGRAM_SECOND": "https://cdn.example/ig2.mp4",
            }
            for variant in variants:
                video = root / variant / "content.mp4"
                video.parent.mkdir(parents=True)
                video.write_bytes(b"mp4")
                (video.parent / "plan.json").write_text(
                    json.dumps({"title": variant, "description": variant, "tags": []}),
                    encoding="utf-8",
                )
                environment[f"VIDEO_PATH_{variant.upper()}"] = str(video)
                environment[f"CONTENT_METADATA_{variant.upper()}"] = str(video.parent / "plan.json")

            youtube_calls = []
            facebook_calls = []
            instagram_calls = []
            with (
                patch.dict(os.environ, environment, clear=True),
                patch.object(
                    publisher,
                    "_publish_youtube",
                    side_effect=lambda path, metadata: youtube_calls.append((path, metadata)) or {"status": "published"},
                ),
                patch.object(
                    publisher,
                    "_publish_facebook_reel",
                    side_effect=lambda path, metadata: facebook_calls.append((path, metadata)) or {"status": "published"},
                ),
                patch.object(
                    publisher,
                    "_publish_instagram",
                    side_effect=lambda account, page_id, caption, url:
                    instagram_calls.append((account, page_id, url)) or {"status": "published"},
                ),
            ):
                result = publisher.publish()

        self.assertEqual(len(result), 6)
        self.assertEqual(len(youtube_calls), 2)
        self.assertEqual(len(facebook_calls), 2)
        self.assertEqual(
            [(account, page_id) for account, page_id, _ in instagram_calls],
            [("instagram_first", "ig-id"), ("instagram_second", "ig-id")],
        )

    def test_publisher_runs_one_video_per_platform_and_records_post_ids(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            memory_dir = root / ".memory"
            memory_dir.mkdir()
            (memory_dir / "vedikamemory.md").write_text("# Memory\n", encoding="utf-8")
            environment = {
                "PUBLISH_ENABLED": "true",
                "YT_CLIENT_SECRET_JSON": "{}",
                "YT_TOKEN_JSON": "{}",
                "META_ACCESS_TOKEN": "test-token",
                "FB_PAGE_ID": "fb-id",
                "IG_PAGE_1_ID": "ig-id",
                "VIDEO_PUBLIC_URL_INSTAGRAM": "https://cdn.example/instagram.mp4",
            }
            for channel in ("youtube", "instagram", "facebook"):
                video = root / channel / "content.mp4"
                video.parent.mkdir()
                video.write_bytes(b"mp4")
                (video.parent / "plan.json").write_text(
                    json.dumps({"title": channel, "description": channel, "tags": []}),
                    encoding="utf-8",
                )
                environment[f"VIDEO_PATH_{channel.upper()}"] = str(video)
                environment[f"CONTENT_METADATA_{channel.upper()}"] = str(video.parent / "plan.json")

            with (
                patch.dict(os.environ, environment, clear=True),
                patch("src.publisher.Path", side_effect=lambda path=".": root / path),
                patch.object(publisher, "_publish_youtube", return_value={"video_id": "yt-id"}),
                patch.object(publisher, "_publish_instagram", return_value={"media_id": "ig-media-id"}),
                patch.object(publisher, "_publish_facebook_reel", return_value={"video_id": "fb-id"}),
            ):
                result = publisher.publish()

            memory = (memory_dir / "vedikamemory.md").read_text(encoding="utf-8")

        self.assertEqual(len(result), 3)
        self.assertIn("published:youtube:yt-id", memory)
        self.assertIn("published:instagram:ig-media-id", memory)
        self.assertIn("published:facebook:fb-id", memory)

    def test_media_upload_accepts_instagram_workflow_outputs(self):
        script = Path(__file__).parents[1] / "scripts" / "upload_public_media.sh"
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            fake_bin = root / "bin"
            fake_bin.mkdir()
            fake_rclone = fake_bin / "rclone"
            fake_rclone.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            fake_rclone.chmod(0o755)
            media = root / "content.mp4"
            media.write_bytes(b"mp4")
            output_file = root / "github-output"
            environment = {
                **os.environ,
                "PATH": f"{fake_bin}{os.pathsep}{os.environ['PATH']}",
                "RCLONE_CONFIG_DATA": "[r2]\ntype = s3\n",
                "RCLONE_REMOTE_PATH": "r2:bucket",
                "RCLONE_PUBLIC_BASE_URL": "https://cdn.example",
                "GITHUB_OUTPUT": str(output_file),
            }
            for output_name, url in (
                ("instagram_first_url", "https://cdn.example/runs/test/first.mp4"),
                ("instagram_second_url", "https://cdn.example/runs/test/second.mp4"),
            ):
                relative_path = url.removeprefix("https://cdn.example/")
                result = subprocess.run(
                    ["bash", str(script), str(media), output_name, relative_path],
                    env=environment,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(f"{output_name}={url}", output_file.read_text(encoding="utf-8"))

    def test_video_factory_splits_narration_and_emits_short_center_caption_cues(self):
        scenes = video_factory._scenes("First scene ends here. Another scene follows!")
        self.assertEqual(scenes, ["First scene ends here.", "Another scene follows!"])
        with tempfile.TemporaryDirectory() as temporary:
            captions = Path(temporary) / "captions.ass"
            video_factory._write_captions(captions, scenes, [2.0, 3.0])
            dialogue = [
                line for line in captions.read_text(encoding="utf-8").splitlines()
                if line.startswith("Dialogue:")
            ]
        self.assertEqual(len(dialogue), 4)
        self.assertTrue(all(len(line.rsplit(",", 1)[-1].split()) <= 2 for line in dialogue))

    def test_youtube_shorts_label_is_added_only_below_one_minute(self):
        metadata = {"title": "Title", "description": "Description", "tags": ["history"]}
        short = publisher._youtube_snippet(metadata, 59.9)
        regular = publisher._youtube_snippet(metadata, 60.0)
        self.assertIn("#Shorts", short["description"])
        self.assertIn("Shorts", short["tags"])
        self.assertNotIn("#Shorts", regular["description"])
        self.assertNotIn("Shorts", regular["tags"])

    def test_vedika_report_has_short_voice_note_length(self):
        message = " ".join(["Daily project update"] * 10)
        text = report_text(message)
        self.assertIn("AI-generated", text)
        self.assertGreaterEqual(len(text.split()), 40)


if __name__ == "__main__":
    unittest.main()

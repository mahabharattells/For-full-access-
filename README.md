# Always Animate (`@always_animate`) — Daily Self-Improving AI Blender Shorts Factory

100% automated, **$0/month**, zero-human, ultra-high-detail 3D YouTube Shorts pipeline powered by **Gemini API + Blender 4.2 LTS + GitHub Actions (8 parallel workers) + YouTube Data API v3**.

## How the Daily Loop Works (Starts Daily at 5:00 PM IST → Drops on YouTube at 6:30 PM IST)
1. **3-Pillar Story Rotation (`pipeline/director.py`)**: Rotates daily across **Real-Life Incidents → Imagination / "What If" → How X Was Accidentally Made**, checks `state/published_history.json` so no topic repeats, writes a 45–52s zero-human narration + shot plan, and generates `edge-tts` narration + bold 3-word uppercase ASS captions + `@always_animate` watermark.
2. **Dynamic Ultra-High-Detail `bpy` Asset Coder (`pipeline/scene_coder.py`)**: Uses `cine_kit.py`, `prop_library.py`, and `state/learnings.json` to write a brand-new custom Blender scene for today's story—strictly zero humans and zero blocky primitives (multi-pass `bmesh`, bevels, rivets, cooling fins, CC0 PBR textures, Fresnel glass & x-ray cutaways).
3. **Self-Repair + Gemini Vision Critic Gate**: Runs Blender headless to render 4 sample keyframes (auto-fixing any Python traceback up to 3 retries), then sends the 4 keyframes to **Gemini Vision** to score detail, lighting, background depth, 9:16 framing, and zero-human compliance—automatically upgrading anything below `8.0/10`.
4. **Video-by-Video Self-Improvement**: Logs new lessons to `state/learnings.json`, promotes hero props scoring `>= 8.5/10` into `prop_library.py`, and tracks YouTube stats in `state/performance.json` to bias future hooks.
5. **8-Worker Parallel Render & Auto-Upload**: Renders `1080x1920` @ 24 fps across 8 parallel Ubuntu runners, stitches the final MP4 with captions, saves a backup to **GitHub Releases**, and uploads directly to YouTube.

## One-Time Setup (4 Minutes on Mobile)
1. **Enable Workflow Write Access**:
   Go to **Settings → Actions → General → Workflow permissions** → select **Read and write permissions** → **Save**.
2. **Add 4 Repository Secrets** (**Settings → Secrets and variables → Actions → New repository secret**):
   - `GEMINI_API_KEY` — Free API key from [Google AI Studio](https://aistudio.google.com/apikey)
   - `YT_CLIENT_ID` — Google Cloud OAuth Client ID (YouTube Data API v3 enabled)
   - `YT_CLIENT_SECRET` — Google Cloud OAuth Client Secret
   - `YT_REFRESH_TOKEN` — Refresh token from [Google OAuth 2.0 Playground](https://developers.google.com/oauthplayground/) (`https://www.googleapis.com/auth/youtube.upload`)
3. **Test Anytime (1 Tap)**:
   Open the **Actions** tab → **Daily Self-Improving AI Blender Shorts Factory** → **Run workflow**.

## Repository Structure
- `cine_kit.py` — Reusable zero-human cinematography, 3-world environments, lighting, CC0 PBR & Fresnel x-ray cutaway toolkit
- `prop_library.py` — Ultra-high-detail hero 3D props (grows automatically as the Visual Critic promotes `>= 8.5/10` assets)
- `course/` — 4-Module Zero-Human Cinematography & Ultra-High-Detail Asset Course + verified proof sheet
- `pipeline/` — `director.py`, `scene_coder.py`, `render_chunk.py`, `assemble_video.py`, `youtube_upload.py`
- `state/` — `published_history.json`, `learnings.json`, `performance.json`
- `.github/workflows/daily_auto_shorts.yml` — Scheduled + manual 8-worker GitHub Actions factory

# Presentation Assets Folder

This folder contains all screenshots and assets for the RedLine presentation.

---

## 📸 Expected Files

After taking all screenshots, you should have:

```
presentation_assets/
├── 01_cli_eval_run.png          ✨ Critical
├── 02_dashboard_homepage.png    ✨ Critical
├── 03_agents_list.png           
├── 04_agent_detail.png          ✨ Important
├── 05_run_detail.png            ✨ Critical
├── 06_failed_case_transcript.png ✨ Critical
├── 07_diffs_list.png            
├── 08_diff_viewer.png           ✨ Critical
├── 09_github_workflow.png       
├── 10_architecture.png          ✨ Critical
├── 11_cli_help.png              
├── 12_load_test.png             (optional)
└── cli_output.txt               (reference - not for PPT)
```

**Total**: 10-12 PNG files

---

## ⚠️ Note on CLI Screenshot

When running `agentbench run --suite baseline`, you might get:

```
503 UNAVAILABLE: This model is currently experiencing high demand
```

**This is normal!** Gemini API has rate limits on the free tier.

### Solutions:

**Option 1: Retry** (Recommended)
```bash
# Wait 1-2 minutes, then retry
sleep 120
agentbench run --suite baseline
```

**Option 2: Use Existing Data**
Instead of running live eval, take screenshot of existing run from dashboard:
1. Open: http://localhost:5173/runs
2. Find a recent completed run
3. Screenshot the detail page

**Option 3: Show the Error** (Alternative narrative)
Screenshot the 503 error itself and use it to explain:
- "Even our demo infrastructure faces real-world rate limits"
- "This is why cost/latency monitoring matters"
- "RedLine handles these gracefully"

---

## ✅ Quick Verification

After taking screenshots:

```bash
# Count files
ls -1 *.png | wc -l
# Should show: 10-12

# Check sizes (all should be >50KB)
ls -lh *.png

# View thumbnails (macOS)
open .
```

---

## 🎨 Image Quality Checklist

Before using in PowerPoint:

✅ **Resolution**: Minimum 1920x1080 for full-screen shots  
✅ **Format**: PNG (better than JPG for screenshots)  
✅ **Text Readable**: Zoom to 100% - can you read all text?  
✅ **No Clutter**: Hide desktop icons, close unnecessary windows  
✅ **Consistent Theme**: Dashboard in same theme (light/dark)  
✅ **Terminal Font**: 24pt minimum (readable from back of room)  

---

## 🔧 Post-Processing (Optional)

If screenshots need cleanup:

**macOS:**
- Preview app: Crop, annotations
- Command: `open <filename> -a Preview`

**Add Annotations:**
- Arrows: Point to important elements
- Highlights: Yellow box around key text
- Numbers: Step 1, 2, 3 for workflows

**Resize for PPT:**
Most screenshots can be used as-is, but if too large:
```bash
# Install ImageMagick if needed
brew install imagemagick

# Resize to 1920 width (maintains aspect ratio)
mogrify -resize 1920x *.png
```

---

## 📦 Ready for PowerPoint

Once all screenshots are verified:

1. Keep files in this folder
2. Reference them in PowerPoint: **Insert → Pictures → This Device**
3. Navigate to: `/Users/abhinavgurkar/RedLine/presentation_assets/`
4. Select screenshot(s)
5. Click "Insert"

---

## 🆘 Troubleshooting

**"Command not found: agentbench"**
```bash
cd /Users/abhinavgurkar/RedLine
source .venv/bin/activate
```

**"Dashboard shows no data"**
```bash
docker exec redline_demo_postgres psql -U redline -d redline -c \
  "SELECT COUNT(*) FROM agents;"
# Should return: 3
```

**"Screenshot too dark/light"**
- Adjust terminal theme
- Use dark mode for consistency
- Increase contrast in System Preferences

---

**Ready to take screenshots?**

```bash
cd /Users/abhinavgurkar/RedLine
./take_screenshots.sh
```

# PowerPoint Assembly Guide

**How to build your presentation using PRESENTATION_SLIDES.md + screenshots**

---

## 📋 Method 1: Manual Assembly (Recommended for Custom Design)

### Step-by-Step:

1. **Open PowerPoint** (or Google Slides / Keynote)

2. **Choose a Theme**
   - Recommended: Professional tech theme (dark or light)
   - Alternative: Create custom theme matching RedLine branding

3. **Create 14 Slides** based on PRESENTATION_SLIDES.md sections

4. **Insert Screenshots** as shown below

---

## 🎨 Slide-by-Slide Assembly

### Slide 1: Title
- **Content**: Project title, tagline, team names, date
- **Screenshot**: None
- **Layout**: Title slide template

---

### Slide 2: The Problem
- **Content**: Traditional Software vs. AI Agents comparison table
- **Screenshot**: None (use table from markdown)
- **Visual**: 
  - Create table in PowerPoint
  - Add icons: ✅ ❌ for comparison

---

### Slide 3: Real-World Failure
- **Content**: $50K incident timeline
- **Screenshot**: None
- **Visual**:
  - Timeline graphic
  - Week 1-4 progression
  - Use emoji: ✅ ⚠️ ❌ 🔥

---

### Slide 4: What is RedLine?
- **Content**: One-sentence definition + 6 core features
- **Screenshot**: `02_dashboard_homepage.png` (insert as preview)
- **Layout**:
  - Left: Text (features list)
  - Right: Screenshot (50% width)

---

### Slide 5: Who Should Use It?
- **Content**: 3 use cases (Company, Student, Teacher)
- **Screenshot**: 
  - `02_dashboard_homepage.png` for Company
  - `05_run_detail.png` for Student
  - `04_agent_detail.png` for Teacher
- **Layout**: 
  - Create 3 sub-slides (one per use case)
  - Each with scenario text + relevant screenshot

---

### Slide 6: Market Comparison
- **Content**: Comparison table (LangSmith, Braintrust, Langfuse vs RedLine)
- **Screenshot**: None
- **Visual**:
  - Create table in PowerPoint
  - Highlight RedLine column in green
  - Add checkmarks: ✅ ❌

---

### Slide 7: What Makes It Agentic?
- **Content**: 3 agent levels (RAG, Stateful, Multi-Agent)
- **Screenshot**: `10_architecture.png` (if created)
- **Visual**:
  - Text boxes for each level
  - Arrows showing progression
  - Insert architecture diagram at bottom

---

### Slide 8: Our Novelty (3 Innovations)
- **Content**: 
  1. LLM-as-a-Judge
  2. Semantic Drift Detection
  3. Multi-Agent Testing

- **Screenshots**:
  - Innovation 1: `06_failed_case_transcript.png` (shows LLM judge verdict)
  - Innovation 2: `08_diff_viewer.png` (shows SILENT_DRIFT)
  - Innovation 3: `04_agent_detail.png` or `10_architecture.png`

- **Layout**: 
  - Create 3 sub-slides
  - Each innovation gets own slide with:
    - Title
    - Problem description
    - Our solution
    - Validation snapshot (screenshot)

---

### Slide 9: Architecture & Tech Stack
- **Content**: System architecture flow + tech stack lists
- **Screenshot**: `10_architecture.png` (required!)
- **Layout**:
  - Top: Architecture diagram (full width)
  - Bottom: Tech stack in 3 columns (Backend, GenAI, Frontend)

---

### Slide 10: Live Demo ⭐ **MOST IMPORTANT**
- **Content**: Demo scenario + 3 steps
- **Screenshots**: **ALL 5 required**
  1. `01_cli_eval_run.png` (Step 1: Run evaluation)
  2. `02_dashboard_homepage.png` (Step 2: Dashboard)
  3. `05_run_detail.png` (Step 2: Run detail)
  4. `06_failed_case_transcript.png` (Step 2: Failed case)
  5. `09_github_workflow.png` (Step 3: GitHub)

- **Layout**: Create 4 sub-slides
  - **10a: Demo Setup** (text only)
  - **10b: CLI Demo** (insert `01_cli_eval_run.png` full width)
  - **10c: Dashboard Investigation** (insert 3 dashboard screenshots in grid)
  - **10d: GitHub PR Blocked** (insert `09_github_workflow.png`)

---

### Slide 11: Results & Impact
- **Content**: Performance metrics + comparison table
- **Screenshot**: `12_load_test.png` (optional)
- **Visual**:
  - Metrics in colored boxes
  - Comparison table
  - If have load test screenshot, insert at bottom

---

### Slide 12: Future Roadmap
- **Content**: Phase 6 features (3 categories)
- **Screenshot**: None
- **Visual**: 
  - 3 columns
  - Icons for each category
  - Bullet points

---

### Slide 13: Conclusion
- **Content**: 5 key takeaways + one-liner
- **Screenshot**: None
- **Visual**:
  - Large text box with takeaways
  - Highlight the one-liner in colored box

---

### Slide 14: Q&A
- **Content**: Common questions + answers
- **Screenshot**: `03_agents_list.png` or `07_diffs_list.png` (as background, 20% opacity)
- **Layout**:
  - Q&A in 2 columns
  - Faded screenshot as background

---

## 🎯 Screenshot Placement Priority

### Must Insert (Critical):
1. ✨ Slide 10b: `01_cli_eval_run.png`
2. ✨ Slide 10c: `05_run_detail.png` + `06_failed_case_transcript.png`
3. ✨ Slide 8b: `08_diff_viewer.png`
4. ✨ Slide 9: `10_architecture.png`

### Should Insert (Important):
5. Slide 4: `02_dashboard_homepage.png`
6. Slide 8a: `06_failed_case_transcript.png`
7. Slide 10d: `09_github_workflow.png`

### Nice to Have:
8. Slide 5: Various dashboard screenshots
9. Slide 11: `12_load_test.png`
10. Slide 14: Any screenshot as background

---

## 📐 PowerPoint Tips

### Image Insertion:
1. **Insert → Pictures → This Device**
2. Navigate to `presentation_assets/`
3. Select screenshot
4. Resize to fit slide (maintain aspect ratio)

### Image Formatting:
- **Border**: Add thin border (1pt, gray) for clarity
- **Shadow**: Subtle shadow for depth
- **Crop**: Remove excess whitespace
- **Compress**: Right-click → Compress Pictures (220 ppi)

### Text Over Images:
- Add semi-transparent overlay (black 60% opacity)
- White text on top for readability

### Alignment:
- Use **Format → Align** to center images
- Distribute evenly if multiple screenshots on one slide

---

## 🎨 Design Recommendations

### Color Scheme:
- **Primary**: Dark blue (#2C3E50)
- **Accent**: Green (#27AE60) for success/pass
- **Warning**: Yellow (#F39C12) for drift
- **Error**: Red (#E74C3C) for fail
- **Background**: White or light gray (#ECEFF1)

### Fonts:
- **Headings**: Montserrat Bold or Roboto Bold
- **Body**: Open Sans or Roboto Regular
- **Code**: Fira Code or Consolas

### Consistency:
- Same layout for similar content
- Consistent screenshot sizes
- Same transition throughout
- Same font sizes (Title: 44pt, Body: 24pt, Code: 18pt)

---

## 📦 Method 2: Marp (Markdown → PPT)

### Install:
```bash
npm install -g @marp-team/marp-cli
```

### Convert:
```bash
cd /Users/abhinavgurkar/RedLine

# Add Marp frontmatter to PRESENTATION_SLIDES.md first
# Then convert:
marp PRESENTATION_SLIDES.md --pptx -o RedLine_Presentation.pptx
```

### Note:
- Marp has limited styling options
- Screenshots must be referenced in markdown:
  ```markdown
  ![Screenshot](presentation_assets/01_cli_eval_run.png)
  ```
- Less flexible than manual assembly
- Good for quick draft, not final presentation

---

## 📦 Method 3: Google Slides

### Steps:
1. Create new Google Slides presentation
2. Choose theme
3. For each slide in PRESENTATION_SLIDES.md:
   - Create new slide
   - Copy text from markdown
   - Insert images: **Insert → Image → Upload from computer**
4. Share link with team

### Advantages:
- Cloud-based (no install)
- Real-time collaboration
- Easy sharing
- Auto-save

### Disadvantages:
- Less powerful than PowerPoint
- Requires internet
- Limited formatting options

---

## ✅ Final Checklist

Before presenting:

```
✅ All 14 slides created
✅ All critical screenshots inserted (Slide 10)
✅ Architecture diagram on Slide 9
✅ Novelty screenshots on Slide 8
✅ Fonts consistent throughout
✅ Color scheme applied
✅ Transitions added (Fade recommended)
✅ Speaker notes added (from markdown)
✅ Spelling checked
✅ File saved as: RedLine_Presentation.pptx
✅ PDF backup created
✅ Presenter view tested
```

---

## 🎤 Presentation Mode Setup

### PowerPoint Settings:
1. **Slideshow → Set Up Show**
2. Enable: "Presenter View"
3. Monitor: "Primary monitor"
4. Click: "Use Presenter View"

### During Presentation:
- **Presenter View** shows:
  - Current slide
  - Next slide preview
  - Speaker notes
  - Timer
- **Audience View** shows:
  - Current slide only (full screen)

---

## 🚀 Quick Start (TL;DR)

```bash
# 1. Take screenshots
cd /Users/abhinavgurkar/RedLine
./take_screenshots.sh

# 2. Verify screenshots
ls presentation_assets/*.png

# 3. Open PowerPoint
# - Create 14 slides from PRESENTATION_SLIDES.md
# - Insert screenshots as listed above
# - Apply theme

# 4. Save
# File → Save As → RedLine_Presentation.pptx

# 5. Practice
# - Run through once
# - 20-25 minutes total
# - 5 minutes for demo (Slide 10)
```

Done! 🎉

# Integration with lminsl.github.io Hugo Site

## Option 1: Add Navigation Link (Recommended)

Add a menu item to your Hugo site that links to the Vercel-hosted voice analyzer.

### Step 1: Update Hugo Config

Edit `/Users/minjaekwon1/lminsl.github.io/config.yml`:

```yaml
# Add to menu section
menu:
    main:
        - identifier: olympiad
          name: olympiad
          url: /olympiad/
          weight: 10
        - identifier: coffee chat
          name: coffee chat
          url: "https://calendly.com/mk8574-princeton/30min"
          weight: 20
        - identifier: voice analyzer    # NEW
          name: "🎙️ voice analyzer"     # NEW
          url: "https://your-voice-analyzer.vercel.app"  # NEW
          weight: 30                   # NEW
```

### Step 2: Deploy Hugo Site

```bash
cd /Users/minjaekwon1/lminsl.github.io
git add config.yml
git commit -m "Add voice analyzer navigation link"
git push origin main
```

## Option 2: Custom Subdomain

Set up `voice.lminsl.github.io` to point to your Vercel app.

### Step 1: DNS Configuration

1. Go to your domain registrar (or GitHub Pages DNS settings)
2. Add CNAME record:
   ```
   voice.lminsl.github.io → cname.vercel-dns.com
   ```

### Step 2: Vercel Domain Setup

1. In Vercel dashboard → Project Settings → Domains
2. Add custom domain: `voice.lminsl.github.io`
3. Vercel will provide DNS configuration instructions

### Step 3: Update Hugo Navigation

```yaml
# In config.yml
- identifier: voice analyzer
  name: "🎙️ voice analyzer"
  url: "https://voice.lminsl.github.io"  # Use subdomain
  weight: 30
```

## Option 3: Hugo Content Integration

Create a dedicated page in your Hugo site that introduces the voice analyzer.

### Step 1: Create Content Page

Create `/Users/minjaekwon1/lminsl.github.io/content/voice-analyzer.md`:

```markdown
---
title: "Voice Recording Analysis"
date: 2025-09-28
draft: false
description: "Personal voice recording analysis system"
---

# Voice Recording Analysis Dashboard

I've developed a personal voice recording analysis system that uses AI to analyze my daily voice recordings and extract insights about habits, patterns, and areas for improvement.

## Features

- **Audio Processing**: Automated analysis of M4A voice recordings
- **AI-Powered Insights**: Uses Google's Gemini AI for behavioral analysis
- **Pattern Recognition**: Identifies recurring themes and habits
- **Search & Aggregation**: Full-text search and content aggregation
- **Custom Analysis**: Re-analyze recordings with custom prompts

## Access

The dashboard is available at: [Voice Analyzer](https://your-voice-analyzer.vercel.app)

*Note: Access is restricted to authorized users only.*

## Technical Details

- **Frontend**: HTML/CSS/JavaScript hosted on Vercel
- **Backend**: Python serverless functions
- **Storage**: AWS S3 for secure data storage
- **AI**: Google Gemini 2.0 Flash for analysis
- **Security**: JWT-based authentication with email whitelist
```

### Step 2: Add to Navigation

```yaml
# In config.yml
- identifier: voice analyzer
  name: "🎙️ voice analyzer"
  url: /voice-analyzer/
  weight: 30
```

## Recommended Approach

**Use Option 1 (Navigation Link)** because:
- ✅ Simple and quick to implement
- ✅ Keeps voice analyzer as separate, secure application
- ✅ No DNS complexity
- ✅ Easy to update Vercel URL if needed

## Implementation Steps

1. **Deploy to Vercel first** (get your final URL)
2. **Update Hugo config** with the Vercel URL
3. **Test integration** - ensure link works from Hugo site
4. **Optional**: Add Option 3 content page for more context

## Security Considerations

- Voice analyzer requires email authentication
- Your Hugo site remains public
- No sensitive data exposed through Hugo integration
- Users must authenticate separately when accessing voice analyzer
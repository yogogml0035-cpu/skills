# 07 Visual Evidence

## Current State

The source directory contains no local chart image files. The Markdown transcripts include 2,778 remote `![视频截图]` links, but the images were not downloaded or inspected as bitmap evidence during this build.

## Implication

The generated Skill supports future chart screenshots by protocol, but its core models are derived from text transcripts and trade records.

## Future Screenshot Evidence Format

When the user later provides K-line or indicator screenshots, add evidence in this format if maintaining the Skill:

| Evidence ID | Layer | Extracted Evidence | Confidence | Supported Pattern |
|-------------|-------|--------------------|------------|-------------------|
| IMG-001-A | 事实摘录 | BTC/USDT 4H, current price visible | High | timeframe detection |
| IMG-001-B | 视觉观察 | price retests broken support from below | Medium | right-side short setup |
| IMG-001-C | 策略推断 | short only if retest fails and stop is above rejection high | Medium | entry plan |
| IMG-001-D | 低置信假设 | broader daily trend unknown due to cropped screenshot | Low | ask for daily chart |

## Upgrade Rule

Single screenshots cannot create high-confidence strategy rules. Upgrade only if the same visual pattern repeats across multiple screenshots or aligns with transcript-derived models.

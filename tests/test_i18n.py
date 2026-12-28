"""Language normalization and translation helpers."""

from __future__ import annotations

import pytest

from macro_pulse.i18n import (
    STRINGS,
    html_lang_attr,
    normalize_lang,
    t,
    translate_component,
    translate_market,
    translate_status,
)


def test_normalize_lang_aliases_and_default() -> None:
    assert normalize_lang(None) == "en"
    assert normalize_lang("EN") == "en"
    assert normalize_lang("zh-CN") == "zh"
    assert normalize_lang("zh_hans") == "zh"


def test_normalize_lang_rejects_unknown() -> None:
    with pytest.raises(ValueError, match="lang must be en or zh"):
        normalize_lang("fr")


def test_translate_dashboard_labels() -> None:
    assert html_lang_attr("zh") == "zh-CN"
    assert t("zh", "kpi.liquidity") == "美联储净流动性"
    assert translate_status("zh", "Inverted") == "倒挂"
    assert translate_status("en", "Flat") == "Flat"
    assert translate_component("zh", "WALCL", "Fed total assets") == "美联储总资产"
    assert translate_market("zh", "Nasdaq 100") == "纳斯达克 100"
    assert translate_market("zh", "CUSTOM") == "CUSTOM"
    assert t("en", "section.calendar") == "Upcoming Macro & Earnings Calendar"
    assert t("zh", "section.calendar") == "本周宏观与财报日历"
    assert t("zh", "event.NFP") == "非农就业"
    from macro_pulse.i18n import calendar_event_label

    assert calendar_event_label("zh", "CLAIMS", "Initial jobless claims", None) == "初请失业金"
    assert calendar_event_label("en", "GDP", "GDP long title", "Q3 2026 third") == (
        "GDP (Q3 2026 third)"
    )
    assert t("en", "section.highlights") == "Comparison highlights"
    assert t("zh", "section.highlights") == "对比要点"
    assert t("en", "section.news") == "Today's top 3"
    assert t("zh", "section.news") == "今日三大要闻"
    assert t("en", "section.risk") == "Market Risk Thermometer"
    assert t("zh", "section.risk") == "市场风险温度计"
    assert t("en", "section.gold_cycle") == "Gold & Dollar Cycle"
    assert t("zh", "section.gold_cycle") == "黄金与美元周期"
    assert "DFII10" in t("en", "gold.method")
    assert "实际利率" in t("zh", "gold.lede")
    assert t("en", "section.polymarket") == "Macro Prediction Odds (Polymarket)"
    assert t("zh", "section.polymarket") == "宏观预测概率 (Polymarket)"
    assert t("zh", "poly.yes") == "是"
    assert "投资建议" in t("zh", "poly.explain_body")
    assert t("en", "risk.tone.risk_on") == "Risk-On"
    assert t("zh", "risk.tone.risk_off") == "风险规避"
    assert t("zh", "risk.regime.calm") == "平静"
    assert t("en", "risk.regime.greed") == "Greed"
    assert "原文" in t("zh", "news.original_language")
    assert t("zh", "watchlist.preset") == "观察名单预设"
    assert t("en", "section.fx") == "Major FX Pairs"
    assert t("zh", "section.fx") == "主要外汇货币对"
    assert t("zh", "th.pair") == "货币对"
    assert "USD/JPY" in t("en", "fx.note")
    assert "报价方向" in t("zh", "fx.note")
    assert t("en", "section.ai_prices") == "AI Token Prices"
    assert t("zh", "ai.group.closed") == "闭源"
    assert t("zh", "ai.group.open") == "开源"
    assert t("zh", "ai.unavailable") == "暂无"
    assert t("en", "warning.ai_prices") == "OpenRouter token prices could not be loaded."
    assert t("en", "byline") == "Built by MacroMeina · Developer"
    assert t("zh", "byline") == "开发者：MacroMeina"
    assert t("en", "about.title") == "About MacroMeina"
    assert t("zh", "about.title") == "关于 MacroMeina"
    assert t("en", "tip.coffee") == "Buy me a book"
    assert t("zh", "tip.coffee") == "给我买本书"
    assert "发开者" not in t("zh", "byline")
    assert "开发者" in t("zh", "about.body")
    assert t("en", "th.macd") == "MACD"
    assert t("zh", "th.vol_price") == "量价"
    assert t("en", "macd.bull") == "Bull"
    assert t("zh", "macd.cross_up") == "金叉"
    assert "20-day average volume" in t("en", "tip.rel_vol")
    assert "量比" in t("zh", "tip.rel_vol")
    assert "MACD(12, 26, 9)" in t("en", "tip.macd")
    assert "金叉上穿" in t("zh", "tip.macd")
    assert t("en", "tip.macd.hist_pct") == "Histogram (% of price):"
    assert t("zh", "tip.macd.hist_pct") == "柱状图占股价:"
    assert "% of price" in t("en", "tip.macd")
    assert "% of price" in t("en", "tech.legend.macd")
    assert "占股价百分比" in t("zh", "tip.macd")
    assert "占股价百分比" in t("zh", "tech.legend.macd")
    assert t("en", "tech.legend_summary") == "How to read Rel Vol, MACD, and Vol/Price"
    assert t("zh", "tech.legend_summary") == "如何阅读量比、MACD 与量价"
    assert "prior session" in t("en", "tip.vol_price")
    assert "量价关系" in t("zh", "tip.vol_price")
    assert t("en", "vp.price_up_vol_up") == "Price up, vol up"
    assert t("zh", "vp.price_down_vol_up") == "价跌量增"
    assert "volume multiple" in t("en", "tech.note")
    assert "量倍" in t("zh", "tech.note")
    assert t("en", "th.volume") == "Volume"
    assert t("zh", "th.volume") == "成交量"
    assert t("zh", "th.rel_vol") == "量比"
    assert t("en", "sector.china-tech") == "China Tech Leaders"
    assert t("zh", "sector.china-tech") == "中国科技"
    assert t("en", "preset.country-etfs") == "Country ETFs"
    assert t("zh", "preset.country-etfs") == "国家 ETF"
    assert t("zh", "tech.0700HK") == "腾讯"
    assert "HKD" in t("en", "sector.china-tech.note")
    assert "港元" in t("zh", "sector.china-tech.note")
    assert t("en", "watchlist.saved_local") == "Saved only in your own browser."
    assert t("zh", "watchlist.saved_local") == "只保存在你自己的浏览器里。"
    assert t("en", "watchlist.remove") == "Remove"
    assert t("zh", "watchlist.remove") == "移除"
    assert t("en", "watchlist.clear") == "Clear all"
    assert t("zh", "watchlist.clear") == "全部清除"
    assert t("en", "watchlist.remove_aria", symbol="AMD") == "Remove AMD"
    assert t("zh", "watchlist.remove_aria", symbol="AMD") == "移除 AMD"
    assert t("en", "watchlist.clear_aria") == "Clear all custom tickers"
    assert t("zh", "watchlist.clear_aria") == "清除全部自定义代码"
    assert t("en", "export.copy") == "Copy X Brief"
    assert t("zh", "export.copy") == "复制推文摘要"
    assert t("en", "export.png") == "Save Card PNG"
    assert t("zh", "export.png") == "导出卡片图"
    assert t("en", "poly.brand") == "Prediction Markets · Polymarket"
    assert t("zh", "poly.brand") == "预测市场 · Polymarket"
    assert t("en", "nav.expand_all") == "Expand All"
    assert t("zh", "nav.collapse_all") == "全部收起"
    assert t("en", "export.copied") == "Copied!"
    assert t("zh", "export.copied") == "已复制"
    assert t("en", "warning.calendar.missing", source="BLS") == "BLS release dates are missing."
    assert t("zh", "warning.calendar.missing", source="BLS") == "BLS 发布日期缺失。"


def test_english_and_chinese_catalogs_share_keys() -> None:
    assert set(STRINGS["en"]) == set(STRINGS["zh"])

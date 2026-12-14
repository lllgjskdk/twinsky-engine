"""English names for stems, branches and solar terms, so English readings carry no Chinese characters.

The same glossary the English answers use (core/localization.py): stems by yin/yang and element, branches by
animal, so 丁未 reads "Yin Fire Goat" and never as pinyin."""
from __future__ import annotations

STEMS = {"甲": "Yang Wood", "乙": "Yin Wood", "丙": "Yang Fire", "丁": "Yin Fire", "戊": "Yang Earth", "己": "Yin Earth",
         "庚": "Yang Metal", "辛": "Yin Metal", "壬": "Yang Water", "癸": "Yin Water"}
BRANCHES = {"子": "Rat", "丑": "Ox", "寅": "Tiger", "卯": "Rabbit", "辰": "Dragon", "巳": "Snake", "午": "Horse", "未": "Goat",
            "申": "Monkey", "酉": "Rooster", "戌": "Dog", "亥": "Pig"}
SOLAR_TERMS = {
    "立春": "Start of Spring", "雨水": "Rain Water", "惊蛰": "Awakening of Insects", "春分": "Spring Equinox",
    "清明": "Clear and Bright", "谷雨": "Grain Rain", "立夏": "Start of Summer", "小满": "Grain Buds",
    "芒种": "Grain in Ear", "夏至": "Summer Solstice", "小暑": "Minor Heat", "大暑": "Major Heat",
    "立秋": "Start of Autumn", "处暑": "End of Heat", "白露": "White Dew", "秋分": "Autumn Equinox",
    "寒露": "Cold Dew", "霜降": "Frost's Descent", "立冬": "Start of Winter", "小雪": "Minor Snow",
    "大雪": "Major Snow", "冬至": "Winter Solstice", "小寒": "Minor Cold", "大寒": "Major Cold",
}


def ganzhi_en(text: str) -> str:
    """戊子 → Yang Earth Rat, 子 → Rat; anything else is returned as it is."""
    names = [STEMS.get(char) or BRANCHES.get(char) for char in str(text)]
    return " ".join(names) if names and all(names) else str(text)


def solar_term_en(name: str) -> str:
    return SOLAR_TERMS.get(name, name)

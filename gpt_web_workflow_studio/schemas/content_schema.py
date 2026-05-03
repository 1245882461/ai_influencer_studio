from typing import Literal

from pydantic import BaseModel, Field


class XhsContent(BaseModel):
    title_options: list[str] = Field(..., min_length=3, max_length=3)
    body: str
    hashtags: list[str] = Field(default_factory=list)


class WeiboContent(BaseModel):
    body: str
    hashtags: list[str] = Field(default_factory=list)


class DouyinContent(BaseModel):
    cover_title: str
    script: str
    hashtags: list[str] = Field(default_factory=list)


class ImagePrompt(BaseModel):
    scene_prompt_cn: str
    scene_prompt_en: str
    negative_prompt_cn: str
    negative_prompt_en: str
    suggested_ratio: str = "4:5"


class ReviewInfo(BaseModel):
    risk_level: Literal["低", "中", "高"]
    risk_notes: list[str] = Field(default_factory=list)
    must_include_disclaimer: bool = True


class ContentPackage(BaseModel):
    xhs: XhsContent
    weibo: WeiboContent
    douyin: DouyinContent
    image: ImagePrompt
    review: ReviewInfo

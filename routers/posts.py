from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from typing import List

import models
import database

router = APIRouter(tags=["Posts"])

@router.get("/windows")
def get_time_windows(db: Session = Depends(database.get_db)):
    windows = db.query(models.TimeWindow).order_by(models.TimeWindow.start_time.desc()).all()
    return windows

@router.get("/posts")
def get_posts_by_window(window_id: int, platform: str = None, db: Session = Depends(database.get_db)):
    query = db.query(models.GeneratedContent).join(models.ScrapedPost).filter(models.ScrapedPost.time_window_id == window_id)
    if platform:
        query = query.filter(models.GeneratedContent.platform == platform)
    
    results = query.order_by(models.ScrapedPost.created_at.desc()).all()
    
    formatted_results = []
    for gen in results:
        formatted_results.append({
            "id": gen.id,
            "post_id": gen.post.id,
            "tweet_id": gen.post.tweet_id,
            "author": gen.post.author,
            "original_text": gen.post.text_content,
            "platform": gen.platform,
            "formatted_content": gen.content,
            "image_url": gen.image_url,
            "scraped_at": gen.post.scraped_at,
            "tweet_created_at": gen.post.created_at
        })
    return formatted_results

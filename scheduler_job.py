import asyncio
import datetime
from sqlalchemy.orm import Session
from database import SessionLocal
from models import TimeWindow, ScrapedPost, GeneratedContent
from scraper import scrape_twitter_user
from ai_formatter import get_formatted_content
from image_extractor import extract_image_from_url

async def run_scraping_job():
    print(f"Starting scheduled scraping job at {datetime.datetime.utcnow()}")
    db = SessionLocal()
    try:
        # Create a new time window
        now = datetime.datetime.utcnow()
        window = TimeWindow(
            start_time=now - datetime.timedelta(minutes=30),
            end_time=now
        )
        db.add(window)
        db.commit()
        db.refresh(window)
        
        # Scrape posts
        posts_data = await scrape_twitter_user(username="BRICSinfo", time_window_minutes=30)
        
        for p_data in posts_data:
            # Check if post already exists
            existing_post = db.query(ScrapedPost).filter(ScrapedPost.tweet_id == p_data["tweet_id"]).first()
            if existing_post:
                continue # Skip already processed
                
            new_post = ScrapedPost(
                tweet_id=p_data["tweet_id"],
                text_content=p_data["text_content"],
                created_at=p_data["created_at"].replace(tzinfo=None), # Remove tz context for universal storage
                author=p_data["author"],
                citations=p_data["citations"],
                time_window_id=window.id
            )
            db.add(new_post)
            db.commit()
            db.refresh(new_post)
            
            # Format content via Perplexity
            formatted_data = await get_formatted_content(p_data["text_content"])
            
            # Extract an image: try citation URLs first, then use inline tweet image
            target_image = p_data.get("inline_image", None) or None
            if p_data["citations"]:
                for cit in p_data["citations"]:
                    img = await extract_image_from_url(cit)
                    if img:
                        target_image = img
                        break
            # Fallback to inline tweet image
            if not target_image and p_data.get("inline_image"):
                target_image = p_data["inline_image"]
            
            # Save generated content
            for platform, content_text in formatted_data.items():
                gen_content = GeneratedContent(
                    post_id=new_post.id,
                    platform=platform,
                    content=content_text,
                    image_url=target_image
                )
                db.add(gen_content)
            db.commit()
            
        print("Scraping job completed successfully.")
    except Exception as e:
        print(f"Error in scraping job: {e}")
    finally:
        db.close()

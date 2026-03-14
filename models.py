from sqlalchemy import Column, Integer, String, DateTime, Text, ForeignKey, JSON
from sqlalchemy.orm import relationship
import datetime
from database import Base

class TimeWindow(Base):
    __tablename__ = "time_windows"
    
    id = Column(Integer, primary_key=True, index=True)
    start_time = Column(DateTime, nullable=False)
    end_time = Column(DateTime, nullable=False)
    
    posts = relationship("ScrapedPost", back_populates="time_window")

class ScrapedPost(Base):
    __tablename__ = "scraped_posts"
    
    id = Column(Integer, primary_key=True, index=True)
    tweet_id = Column(String(50), unique=True, index=True, nullable=False)
    text_content = Column(Text, nullable=False)
    created_at = Column(DateTime, nullable=False)
    scraped_at = Column(DateTime, default=datetime.datetime.utcnow)
    author = Column(String(100), nullable=False)
    citations = Column(JSON, default=list)  # Store list of extracted URLs
    
    time_window_id = Column(Integer, ForeignKey("time_windows.id"))
    time_window = relationship("TimeWindow", back_populates="posts")
    
    generated_content = relationship("GeneratedContent", back_populates="post")

class GeneratedContent(Base):
    __tablename__ = "generated_content"
    
    id = Column(Integer, primary_key=True, index=True)
    post_id = Column(Integer, ForeignKey("scraped_posts.id"), nullable=False)
    platform = Column(String(50), nullable=False) # e.g., 'telegram', 'instagram', 'discord', 'threads', 'whatsapp'
    content = Column(Text, nullable=False)
    image_url = Column(String(500), nullable=True) # Extracted from citations
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    
    post = relationship("ScrapedPost", back_populates="generated_content")

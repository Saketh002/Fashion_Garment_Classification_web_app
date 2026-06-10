import uuid
from datetime import datetime
from sqlalchemy import Column, String, Boolean, DateTime, ForeignKey, Integer, Text
from sqlalchemy.orm import relationship
from database import Base


def _uuid() -> str:
    return str(uuid.uuid4())


class Image(Base):
    __tablename__ = "images"

    id = Column(String, primary_key=True, default=_uuid)
    filename = Column(String, nullable=False)
    original_name = Column(String, nullable=False)
    upload_timestamp = Column(DateTime, default=datetime.utcnow, nullable=False)
    classification_status = Column(String, default="pending", nullable=False)
    ai_description = Column(Text, nullable=True)

    attributes = relationship("GarmentAttribute", back_populates="image", uselist=False, cascade="all, delete-orphan")
    annotations = relationship("Annotation", back_populates="image", cascade="all, delete-orphan")


class GarmentAttribute(Base):
    __tablename__ = "garment_attributes"

    id = Column(String, primary_key=True, default=_uuid)
    image_id = Column(String, ForeignKey("images.id", ondelete="CASCADE"), nullable=False, unique=True)

    garment_type = Column(String, nullable=True)
    style = Column(String, nullable=True)
    material = Column(String, nullable=True)
    color_palette = Column(String, nullable=True)   # JSON array stored as string
    pattern = Column(String, nullable=True)
    season = Column(String, nullable=True)
    occasion = Column(String, nullable=True)
    consumer_profile = Column(String, nullable=True)
    trend_notes = Column(Text, nullable=True)
    location_continent = Column(String, nullable=True)
    location_country = Column(String, nullable=True)
    location_city = Column(String, nullable=True)
    year = Column(Integer, nullable=True)
    month = Column(Integer, nullable=True)
    embedding = Column(Text, nullable=True)   # JSON float array from text-embedding-3-small

    image = relationship("Image", back_populates="attributes")


class Annotation(Base):
    __tablename__ = "annotations"

    id = Column(String, primary_key=True, default=_uuid)
    image_id = Column(String, ForeignKey("images.id", ondelete="CASCADE"), nullable=False)
    text = Column(Text, nullable=False)
    tags = Column(String, nullable=True)            # JSON array stored as string
    is_ai_generated = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    created_by = Column(String, nullable=True)

    image = relationship("Image", back_populates="annotations")

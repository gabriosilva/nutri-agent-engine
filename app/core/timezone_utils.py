import datetime
from typing import Optional
import pytz
from app.core.config import settings


class TimezoneUtils:
    """Centralized timezone management utility for consistent datetime handling."""
    
    @staticmethod
    def get_user_timezone(user_timezone: Optional[str] = None) -> pytz.BaseTzInfo:
        """Get timezone object for user. Falls back to default timezone if none provided."""
        timezone_name = user_timezone or settings.DEFAULT_TIMEZONE
        return pytz.timezone(timezone_name)
    
    @staticmethod
    def utc_to_user_tz(utc_dt: datetime.datetime, user_timezone: Optional[str] = None) -> datetime.datetime:
        """Convert UTC datetime to user's timezone."""
        if utc_dt is None:
            return None
            
        # Ensure the datetime is timezone-aware and in UTC
        if utc_dt.tzinfo is None:
            utc_dt = pytz.UTC.localize(utc_dt)
        elif utc_dt.tzinfo != pytz.UTC:
            utc_dt = utc_dt.astimezone(pytz.UTC)
        
        user_tz = TimezoneUtils.get_user_timezone(user_timezone)
        return utc_dt.astimezone(user_tz)
    
    @staticmethod
    def user_tz_to_utc(local_dt: datetime.datetime, user_timezone: Optional[str] = None) -> datetime.datetime:
        """Convert user timezone datetime to UTC."""
        if local_dt is None:
            return None
            
        user_tz = TimezoneUtils.get_user_timezone(user_timezone)
        
        # If datetime is naive, assume it's in user's timezone
        if local_dt.tzinfo is None:
            local_dt = user_tz.localize(local_dt)
        
        return local_dt.astimezone(pytz.UTC)
    
    @staticmethod
    def now_in_user_tz(user_timezone: Optional[str] = None) -> datetime.datetime:
        """Get current datetime in user's timezone."""
        user_tz = TimezoneUtils.get_user_timezone(user_timezone)
        return datetime.datetime.now(user_tz)
    
    @staticmethod
    def now_in_utc() -> datetime.datetime:
        """Get current datetime in UTC."""
        return datetime.datetime.now(pytz.UTC)
    
    @staticmethod
    def date_range_to_utc(start_date: datetime.date, end_date: datetime.date, 
                         user_timezone: Optional[str] = None) -> tuple[datetime.datetime, datetime.datetime]:
        """Convert date range to UTC datetime range for database queries."""
        user_tz = TimezoneUtils.get_user_timezone(user_timezone)
        
        # Start of day in user timezone
        start_dt = user_tz.localize(datetime.datetime.combine(start_date, datetime.time.min))
        # End of day in user timezone  
        end_dt = user_tz.localize(datetime.datetime.combine(end_date, datetime.time.max))
        
        return start_dt.astimezone(pytz.UTC), end_dt.astimezone(pytz.UTC)
    
    @staticmethod
    def today_range_utc(user_timezone: Optional[str] = None) -> tuple[datetime.datetime, datetime.datetime]:
        """Get today's date range in UTC for database queries."""
        user_tz = TimezoneUtils.get_user_timezone(user_timezone)
        today = datetime.datetime.now(user_tz).date()
        return TimezoneUtils.date_range_to_utc(today, today, user_timezone)
    
    @staticmethod
    def days_ago_range_utc(days: int, user_timezone: Optional[str] = None) -> tuple[datetime.datetime, datetime.datetime]:
        """Get date range from N days ago until now in UTC for database queries."""
        user_tz = TimezoneUtils.get_user_timezone(user_timezone)
        today = datetime.datetime.now(user_tz).date()
        start_date = today - datetime.timedelta(days=days)
        return TimezoneUtils.date_range_to_utc(start_date, today, user_timezone)
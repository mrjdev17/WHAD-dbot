#!/usr/bin/env python3
"""
Script to clear the ATH cache
Run this after updating the code to ensure fresh calculations
"""

from services.ath_cache_manager import ath_cache_manager

if __name__ == "__main__":
    # Clear all cached results
    ath_cache_manager.clear_cache()
    print("ATH cache cleared successfully!")
    
    # Show stats
    stats = ath_cache_manager.get_stats()
    print(f"Cache stats after clearing: {stats}")
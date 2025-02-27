import os
from dotenv import load_dotenv
import tweepy
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from textblob import TextBlob
from tabulate import tabulate
import requests
from typing import Dict, List, Tuple, Optional
import plotext as plt
from colorama import Fore, Style
import time

load_dotenv()

class Web3SocialHandler:
    def __init__(self, tokens=None):
        """Initialize social media handler with API keys"""
        self.twitter_bearer_token = os.getenv('TWITTER_BEARER_TOKEN')
        self.tokens = tokens or {}
        
        # Initialize Twitter client with clear paid API messaging
        if self.twitter_bearer_token:
            try:
                self.twitter_client = tweepy.Client(bearer_token=self.twitter_bearer_token)
                print(Fore.GREEN + "Twitter API v2 initialized successfully" + Style.RESET_ALL)
            except Exception as e:
                print(Fore.RED + f"Error initializing Twitter API: {str(e)}" + Style.RESET_ALL)
                self.twitter_client = None
        else:
            print(Fore.YELLOW + """
Twitter API features require a paid API key (Basic tier: $100/month)
To enable social analysis:
1. Sign up for Twitter API access at https://developer.twitter.com
2. Purchase Basic tier or higher
3. Add your Bearer Token to .env file as TWITTER_BEARER_TOKEN
Social analysis features will be limited until API access is configured.
""" + Style.RESET_ALL)
            self.twitter_client = None

    def get_token_social_data(self, token_symbol: str, hours: int = 24) -> Dict:
        """Get social media data for a token"""
        # Check if token exists in our list (case-insensitive)
        token_exists = token_symbol.upper() in [t.upper() for t in self.tokens.keys()]
        if not token_exists:
            print(f"{Fore.YELLOW}Warning: Token {token_symbol} not in known tokens list. Proceeding with analysis anyway...{Style.RESET_ALL}")
        
        # Clean token symbol
        search_term = token_symbol.strip('$').lower()
        
        # Get tweets
        tweets = self._get_recent_tweets(f"${search_term}", hours)
        
        # Analyze sentiment
        sentiment_data = self._analyze_sentiment(tweets)
        
        # Get price data
        price_data = self._get_price_data(search_term, hours)
        
        # Calculate correlation
        correlation = self._calculate_correlation(sentiment_data, price_data)
        
        # Format report
        report = self._format_social_report(
            token_symbol,
            tweets,
            sentiment_data,
            price_data,
            correlation
        )
        
        return report

    def _get_recent_tweets(self, search_term: str, hours: int) -> List[Dict]:
        """Get recent tweets for a search term"""
        if not self.twitter_client:
            return []
            
        tweets = []
        try:
            # Clean search term and create query
            clean_term = search_term.strip('$').upper()
            # Remove cashtag operator and use plain text search
            query = f"{clean_term} crypto -is:retweet lang:en"
            
            try:
                response = self.twitter_client.search_recent_tweets(
                    query=query,
                    max_results=10,  # Keep it small to avoid rate limits
                    tweet_fields=['created_at', 'public_metrics']
                )
                
                if response and response.data:
                    for tweet in response.data:
                        created_at = tweet.created_at
                        if created_at >= datetime.utcnow() - timedelta(hours=hours):
                            tweets.append({
                                'text': tweet.text,
                                'created_at': created_at,
                                'likes': tweet.public_metrics['like_count'],
                                'retweets': tweet.public_metrics['retweet_count']
                            })
                
            except tweepy.TooManyRequests:
                print(Fore.YELLOW + "Rate limit reached. Try again in a few minutes." + Style.RESET_ALL)
            except Exception as e:
                print(Fore.RED + f"Error fetching tweets: {str(e)}" + Style.RESET_ALL)
                
        except Exception as e:
            print(Fore.RED + f"Error in tweet search: {str(e)}" + Style.RESET_ALL)
            
        if not tweets:
            print(Fore.YELLOW + f"No tweets found for {clean_term} in the last {hours} hours" + Style.RESET_ALL)
            
        return tweets

    def _analyze_sentiment(self, tweets: List[Dict]) -> Dict:
        """Analyze sentiment of tweets"""
        sentiments = []
        
        for tweet in tweets:
            analysis = TextBlob(tweet['text'])
            sentiment = analysis.sentiment.polarity
            
            # Classify sentiment
            if sentiment > 0:
                category = 'positive'
            elif sentiment < 0:
                category = 'negative'
            else:
                category = 'neutral'
                
            sentiments.append({
                'score': sentiment,
                'category': category,
                'timestamp': tweet['created_at']
            })
            
        # Calculate aggregates
        if sentiments:
            avg_sentiment = sum(s['score'] for s in sentiments) / len(sentiments)
            categories = {
                'positive': len([s for s in sentiments if s['category'] == 'positive']),
                'negative': len([s for s in sentiments if s['category'] == 'negative']),
                'neutral': len([s for s in sentiments if s['category'] == 'neutral'])
            }
        else:
            avg_sentiment = 0
            categories = {'positive': 0, 'negative': 0, 'neutral': 0}
            
        return {
            'average': avg_sentiment,
            'categories': categories,
            'timeline': sentiments
        }

    def _get_price_data(self, token: str, hours: int) -> List[Dict]:
        """Get historical price data from DEXScreener"""
        try:
            # DEXScreener API endpoint
            url = f"https://api.dexscreener.com/latest/dex/tokens/{token}"
            response = requests.get(url)
            data = response.json()
            
            if 'pairs' in data and data['pairs']:
                pair = data['pairs'][0]  # Use first pair
                
                # Extract hourly prices
                prices = []
                now = datetime.utcnow()
                for i in range(hours):
                    timestamp = now - timedelta(hours=i)
                    # Note: This is simplified - would need actual historical API
                    prices.append({
                        'timestamp': timestamp,
                        'price': float(pair['priceUsd'])
                    })
                    
                return prices
                
        except Exception as e:
            print(Fore.RED + f"Error fetching price data: {str(e)}" + Style.RESET_ALL)
            
        return []

    def _calculate_correlation(self, sentiment_data: Dict, price_data: List[Dict]) -> float:
        """Calculate correlation between sentiment and price"""
        if not sentiment_data['timeline'] or not price_data:
            return 0
            
        # Create time-aligned series
        df = pd.DataFrame(sentiment_data['timeline'])
        df['hour'] = df['timestamp'].dt.hour
        
        price_df = pd.DataFrame(price_data)
        price_df['hour'] = price_df['timestamp'].dt.hour
        
        # Aggregate by hour
        hourly_sentiment = df.groupby('hour')['score'].mean()
        hourly_price = price_df.groupby('hour')['price'].mean()
        
        # Calculate correlation
        correlation = hourly_sentiment.corr(hourly_price)
        return correlation if not np.isnan(correlation) else 0

    def _format_social_report(self, token: str, tweets: List[Dict], 
                            sentiment: Dict, prices: List[Dict], 
                            correlation: float) -> str:
        """Format social analysis report"""
        # Header
        report = [
            f"\n{Fore.CYAN}Social Analysis Report for {token}{Style.RESET_ALL}",
            "═" * 50 + "\n"
        ]
        
        # Tweet Statistics
        tweet_stats = [
            ["Total Tweets", len(tweets)],
            ["Positive Tweets", sentiment['categories']['positive']],
            ["Negative Tweets", sentiment['categories']['negative']],
            ["Neutral Tweets", sentiment['categories']['neutral']],
            ["Average Sentiment", f"{sentiment['average']:.2f}"]
        ]
        report.append(tabulate(tweet_stats, tablefmt="simple"))
        
        # Sentiment Distribution Chart
        plt.clear_figure()
        categories = ['Positive', 'Neutral', 'Negative']
        values = [sentiment['categories'][c.lower()] for c in categories]
        plt.bar(categories, values)
        plt.title("Sentiment Distribution")
        report.append("\n" + plt.build())
        
        # Price Correlation
        report.append(f"\nPrice-Sentiment Correlation: {correlation:.2f}")
        
        # Price Chart with Sentiment Overlay
        if prices:
            plt.clear_figure()
            times = [p['timestamp'].strftime('%H:00') for p in prices]
            price_values = [p['price'] for p in prices]
            plt.plot(times, price_values, label="Price")
            plt.title("Price Movement (24h)")
            report.append("\n" + plt.build())
        
        return "\n".join(report) 
## Summary
Using a 22 GB sample of the Kaggle Amazon US Customer Reviews dataset (https://github.com/Yuheng-Mao/STAT405-final-project), we investigate whether dissatisfied customers (1–2 stars) write significantly longer reviews than satisfied customers (4–5 stars) across different product categories. 

To address skewness and selection bias, we compare medians, means, and distributions using product-level cluster bootstrap confidence intervals, incorporate differential weighting for Vine and Verified Purchase reviews, and conduct longitudinal time-series analyses across review dates. 

## Data Exploration & Statistical Analysis   

- Category-Level Summary & Visualization (LS): Compute average/median review lengths and star ratings across top-N product categories, accompanied by comparative distribution plots. 
- Independence & Association Tests (CD): Perform statistical independence tests to evaluate whether review length and star rating distributions are significantly dependent.
- High-Volume Products & Categories Analysis (YM): Identify the specific products and categories with the highest review volumes and examine shared structural characteristics.
- Longitudinal Time-Trend Analysis (YJ): Track temporal trajectories and seasonal shifts in review length and rating dynamics across review years and months.


- On Category-Specific Deep Dive & Weighting (AC, Calvin, MA): Apply differential weights for Vine and Verified Purchase reviews to adjust for reviewer credibility. Estimate conditional probabilities P(High star | long review).
- Conduct within-product comparisons (comparing low- vs. high-rated reviews for the exact same product_id) alongside category-specific time-series trends.

## Project Milestones & Deadlines   

- Data Exploration: November 20, 2026
- Statistical Modeling: November 24, 2026 (Tuesday of the week following Data Exploration)
- Presentation Slides: December 2, 2026
- Final Deliverable (Report & Code): December 8, 2026   

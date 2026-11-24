library(dplyr)
library(tidyr)
library(ggplot2)
library(scales)

full_cat <- read.delim("full_category_metrics.tsv", sep = "\t", stringsAsFactors = FALSE) %>%
  filter(product_category != "") %>%
  arrange(desc(total_reviews))

top10_names <- full_cat %>% slice_head(n = 10) %>% pull(product_category)
top10_cat   <- full_cat %>% filter(product_category %in% top10_names)

write.csv(top10_cat, "LS_Top10_Full_Summary.csv", row.names = FALSE)

if (requireNamespace("data.table", quietly = TRUE)) {
  reviews <- data.table::fread("full_voted_reviews.tsv", header = FALSE, sep = "\t", data.table = FALSE)
} else {
  reviews <- read.delim("full_voted_reviews.tsv", header = FALSE, sep = "\t", stringsAsFactors = FALSE)
}

colnames(reviews) <- c(
  "product_category", "star_rating", "helpful_votes", "total_votes",
  "final_Y", "vine", "verified_purchase", "body_length", "review_date"
)

df_top10 <- reviews %>%
  filter(product_category %in% top10_names, body_length > 0)

sink("LS_full_statistical_results.txt")
cat("=== 1. TOP 10 CATEGORIES 100% FULL DATA SUMMARY ===\n")
print(top10_cat)

cat("\n=== 2. EXACT QUANTILES & IQR (100% VOTED SAMPLE) ===\n")
exact_quantiles <- df_top10 %>%
  group_by(product_category) %>%
  summarise(
    n_voted_full = n(),
    median_len   = median(body_length),
    q25_len      = quantile(body_length, 0.25),
    q75_len      = quantile(body_length, 0.75),
    median_Y     = median(final_Y),
    mean_Y       = mean(final_Y),
    .groups      = "drop"
  )
print(exact_quantiles)

cat("\n=== 3. KRUSKAL-WALLIS NON-PARAMETRIC TESTS (100% VOTED SAMPLE) ===\n")
print(kruskal.test(body_length ~ product_category, data = df_top10))
print(kruskal.test(final_Y ~ product_category, data = df_top10))

cat("\n=== 4. BINOMIAL GLM FOR FINAL Y (total_votes >= 5, 100% RELIABLE SAMPLE) ===\n")
df_reliable <- df_top10 %>% filter(total_votes >= 5)
cat("Reliable sample size (total_votes >= 5):", nrow(df_reliable), "\n\n")

glm_fit <- glm(
  cbind(helpful_votes, total_votes - helpful_votes) ~
    log10(body_length) * product_category + factor(star_rating) + vine + verified_purchase,
  family = binomial(link = "logit"),
  data = df_reliable
)
print(summary(glm_fit))
cat("\n--- ANOVA Type I Deviance Table ---\n")
print(anova(glm_fit, test = "Chisq"))
sink()

pdf("LS_Full_Analysis_Plots.pdf", width = 10, height = 6.5)

p1 <- ggplot(top10_cat, aes(x = reorder(product_category, avg_length), y = avg_length, fill = avg_star)) +
  geom_col(width = 0.7) +
  geom_text(
    aes(label = sprintf("%.1f chars | %.2f★ | Weighted Help: %.1f%%", avg_length, avg_star, weighted_help_ratio * 100)),
    hjust = -0.04, size = 3.2
  ) +
  coord_flip() +
  scale_fill_viridis_c(option = "mako", direction = -1, name = "Avg Star") +
  scale_y_continuous(expand = expansion(mult = c(0, 0.45))) +
  labs(
    title = "Top 10 Categories (100% Full Cleaned Data): Length, Stars & Final Y",
    x = NULL, y = "Average Review Body Length (Characters)"
  ) +
  theme_minimal(base_size = 12) +
  theme(panel.grid.major.y = element_blank())
print(p1)

p2 <- ggplot(df_top10, aes(x = reorder(product_category, body_length, FUN = median), y = body_length, fill = product_category)) +
  geom_boxplot(outlier.shape = NA, width = 0.55, show.legend = FALSE) +
  stat_summary(fun = mean, geom = "point", shape = 23, size = 2.5, fill = "white") +
  scale_y_log10(breaks = c(10, 50, 100, 300, 1000, 3000), labels = comma) +
  coord_flip(ylim = c(10, 4000)) +
  labs(
    title = "Review Length Distribution Across Top 10 Categories (100% Voted Sample)",
    subtitle = "Vertical bar = Median | White diamond = Mean",
    x = NULL, y = "Review Body Length (Characters, Log10 Scale)"
  ) +
  theme_minimal(base_size = 12)
print(p2)

p3 <- df_reliable %>%
  mutate(len_bin = cut(log10(body_length), breaks = 18)) %>%
  group_by(product_category, len_bin) %>%
  summarise(
    mid_len = median(body_length),
    mean_Y  = mean(final_Y),
    n       = n(),
    .groups = "drop"
  ) %>%
  filter(n >= 50) %>%
  ggplot(aes(x = mid_len, y = mean_Y, color = product_category)) +
  geom_line(linewidth = 0.9, alpha = 0.85) +
  geom_point(size = 1.8) +
  scale_x_log10(labels = comma) +
  scale_y_continuous(labels = percent_format(accuracy = 1)) +
  labs(
    title = "How Review Length Drives Helpfulness Ratio (Final Y) — Full Reliable Sample",
    subtitle = "Binned median length vs. mean Final Y (filtered to reviews with >= 5 total votes)",
    x = "Review Body Length (Characters, Log10 Scale)",
    y = "Mean Helpfulness Ratio (help / total vote)",
    color = "Category"
  ) +
  theme_minimal(base_size = 12)
print(p3)

dev.off()

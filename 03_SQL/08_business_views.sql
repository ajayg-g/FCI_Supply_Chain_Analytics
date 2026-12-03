USE `da02_india_fci_intelligence`;

CREATE VIEW vw_procurement_summary AS SELECT marketing_season, commodity, period_status, COUNT(*) AS source_rows, COUNT(procurement_lmt) AS reported_rows, SUM(CASE WHEN procurement_lmt IS NULL THEN 1 ELSE 0 END) AS missing_rows, SUM(CASE WHEN procurement_lmt=0 THEN 1 ELSE 0 END) AS zero_rows, SUM(procurement_lmt) AS reported_procurement_lmt FROM fact_procurement GROUP BY marketing_season, commodity, period_status;

CREATE VIEW vw_procurement_rankings AS SELECT marketing_season, commodity, source_geography, procurement_lmt, period_status, DENSE_RANK() OVER (PARTITION BY marketing_season, commodity ORDER BY procurement_lmt DESC) AS procurement_rank FROM fact_procurement WHERE procurement_lmt IS NOT NULL;

CREATE VIEW vw_warehouse_summary AS SELECT report_month, SUM(capacity_lmt) AS capacity_lmt, SUM(stocks_held_lmt) AS stock_lmt, ROUND(100.0*SUM(stocks_held_lmt)/NULLIF(SUM(capacity_lmt),0),4) AS weighted_utilization_pct, SUM(utilization_review_flag) AS review_rows FROM fact_warehouse_storage GROUP BY report_month;

CREATE VIEW vw_warehouse_state AS SELECT state_ut, report_month, capacity_tonnes, stocks_held_tonnes, capacity_minus_stock_tonnes, reported_utilization_pct, calculated_utilization_pct, utilization_review_flag, zero_capacity_flag FROM fact_warehouse_storage;

CREATE VIEW vw_regional_stock_snapshot AS SELECT as_of_date, commodity, SUM(stock_lmt) AS stock_lmt, SUM(CASE WHEN official_estimate_flag=1 THEN stock_lmt ELSE 0 END) AS estimated_lmt, SUM(CASE WHEN official_estimate_flag=0 THEN stock_lmt ELSE 0 END) AS non_estimated_lmt FROM fact_regional_stock GROUP BY as_of_date, commodity;

CREATE VIEW vw_movement_summary AS SELECT report_month, commodity, SUM(movement_tonnes) AS movement_tonnes FROM fact_foodgrain_movement GROUP BY report_month, commodity;

CREATE VIEW vw_distribution_summary AS SELECT report_month, commodity, SUM(allocation_tonnes) AS allocation_tonnes, SUM(offtake_tonnes) AS offtake_tonnes, SUM(allocation_tonnes)-SUM(offtake_tonnes) AS net_gap_tonnes, ROUND(100.0*SUM(offtake_tonnes)/NULLIF(SUM(allocation_tonnes),0),4) AS offtake_ratio_pct, SUM(offtake_above_allocation_flag) AS review_rows FROM fact_wheat_distribution GROUP BY report_month, commodity;

CREATE VIEW vw_distribution_state AS SELECT state_ut, report_month, commodity, allocation_tonnes, offtake_tonnes, allocation_minus_offtake_tonnes, offtake_to_allocation_pct, offtake_above_allocation_flag, zero_allocation_flag FROM fact_wheat_distribution;

CREATE VIEW vw_economic_cost_trend AS SELECT financial_year, commodity, economic_cost_inr_per_quintal, pool_cost_inr_per_quintal, procurement_incidental_inr_per_quintal, distribution_cost_inr_per_quintal, economic_cost_inr_per_quintal-LAG(economic_cost_inr_per_quintal) OVER (PARTITION BY commodity ORDER BY financial_year) AS previous_year_change FROM fact_economic_cost;

CREATE VIEW vw_monthly_inventory AS SELECT as_of_date, commodity, stock_lmt, stock_tonnes, mom_change_lmt, mom_change_pct, yoy_change_lmt, yoy_change_pct FROM fact_monthly_inventory;

CREATE VIEW vw_buffer_adequacy AS SELECT as_of_date, commodity, stock_lmt, norm_lmt, stock_lmt-norm_lmt AS surplus_lmt, ROUND(100.0*stock_lmt/NULLIF(norm_lmt,0),4) AS stock_to_norm_pct, adequacy_status FROM fact_quarterly_stock_adequacy;

CREATE VIEW vw_buffer_summary AS SELECT commodity, COUNT(*) AS observations, SUM(CASE WHEN stock_lmt>norm_lmt THEN 1 ELSE 0 END) AS above_norm, SUM(CASE WHEN stock_lmt=norm_lmt THEN 1 ELSE 0 END) AS at_norm, SUM(CASE WHEN stock_lmt<norm_lmt THEN 1 ELSE 0 END) AS below_norm, MIN(stock_to_norm_pct) AS minimum_ratio FROM vw_buffer_adequacy GROUP BY commodity;

CREATE VIEW vw_national_storage_history AS SELECT year, capacity_lmt, stocks_held_lmt, reported_utilization_pct, calculated_utilization_pct FROM fact_national_storage_history;

CREATE VIEW vw_quality_summary AS SELECT 'procurement_missing' AS observation, COUNT(*) AS row_count FROM fact_procurement WHERE procurement_lmt IS NULL UNION ALL SELECT 'procurement_zero', COUNT(*) FROM fact_procurement WHERE procurement_lmt=0 UNION ALL SELECT 'partial_season', COUNT(*) FROM fact_procurement WHERE partial_season_flag=1 UNION ALL SELECT 'estimated_stock', COUNT(*) FROM fact_regional_stock WHERE official_estimate_flag=1 UNION ALL SELECT 'warehouse_review', COUNT(*) FROM fact_warehouse_storage WHERE utilization_review_flag=1 UNION ALL SELECT 'offtake_review', COUNT(*) FROM fact_wheat_distribution WHERE offtake_above_allocation_flag=1;

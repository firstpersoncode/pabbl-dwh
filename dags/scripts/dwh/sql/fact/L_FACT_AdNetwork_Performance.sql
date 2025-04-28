-- Check if the table exists
SELECT COUNT(*) INTO @table_exists
FROM information_schema.tables
WHERE table_schema = 'PabblDWH'
  AND table_name = 'L_FACT_AdNetwork_Performance';

-- Truncate if exists and Create if not exists
SET @final_sql := IF(
    @table_exists > 0,
    'TRUNCATE TABLE PabblDWH.L_FACT_AdNetwork_Performance;',
    'CREATE TABLE `L_FACT_AdNetwork_Performance` (
	  `date` date DEFAULT NULL,
	  `provider` varchar(200),
	  `appName` varchar(200),
	  `category` varchar(200) DEFAULT NULL,
	  `revenue` double DEFAULT NULL,
	  `offerwallOpen` double DEFAULT NULL,
	  `adImpression` bigint(20) DEFAULT NULL,
	  `uniqueAdImpression` binary(0) DEFAULT NULL,
	  `conversions` bigint(20) DEFAULT NULL,
	  `uniqueConversion` bigint(20) DEFAULT NULL,
	  `uniqueClick` bigint(20) DEFAULT NULL,
	  `click` bigint(20) DEFAULT NULL,
	  `instructionClick` bigint(20) DEFAULT NULL,
	  `networkConsentGiven` binary(0) DEFAULT NULL,
	  `dau` bigint(20) DEFAULT NULL
	) ENGINE=InnoDB DEFAULT CHARSET=utf8;
'
);

-- Set index if table just created
SET @final_idx := IF(
    @table_exists > 0,
    'SELECT 1;',
    'ALTER TABLE PabblDWH.L_FACT_AdNetwork_Performance
	ADD INDEX idx_adnetwork_date (date),
	ADD INDEX idx_adnetwork_app_provider (appName, provider);
'
);

-- Prepare and execute the dynamic statement
PREPARE stmt FROM @final_sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

PREPARE stmt_idx FROM @final_idx;
EXECUTE stmt_idx;
DEALLOCATE PREPARE stmt_idx;

-- Insert data into the table
INSERT INTO PabblDWH.L_FACT_AdNetwork_Performance
SELECT
    DATE(date) AS date,
    CASE
        WHEN provider = 'Digital Turbine Offerwall' THEN 'Digital Turbine'
        ELSE provider
    END AS provider,
    CASE
        WHEN LOWER(appName) LIKE 'adsgift%' THEN 'Adsgift'
        WHEN LOWER(appName) LIKE 'by.u%' THEN 'By.U'
        WHEN LOWER(appName) LIKE 'roli%' THEN 'Roli'
        ELSE appName
    END AS appName,
    category,
    revenue,
    offerwallOpen,
    adImpression,
    uniqueAdImpression,
    conversions,
    uniqueConversion,
    uniqueClick,
    click,
    instructionClick,
    networkConsentGiven,
    dau
FROM (
    SELECT
        date,
        provider,
        appName,
        'Offerwall' AS category,
        revenue,
        offerwallImpressions AS offerwallOpen,
        NULL AS adImpression,
        NULL AS uniqueAdImpression,
        NULL AS conversions,
        NULL AS uniqueConversion,
        NULL AS uniqueClick,
        NULL AS click,
        NULL AS instructionClick,
        NULL AS networkConsentGiven,
        NULL AS dau
    FROM L_STG_Adjoe_AdStats
    UNION ALL
    SELECT
        date,
        provider,
        appName,
        'Offerwall' AS category,
        payout AS revenue,
        NULL AS offerwallOpen,
        impressions AS adImpression,
        NULL AS uniqueAdImpression,
        conversions,
        NULL AS uniqueConversion,
        distinctClicks,
        grossClicks,
        NULL AS instructionClick,
        NULL AS networkConsentGiven,
        NULL AS dau
    FROM L_STG_Adgem_AdStats
    UNION ALL
    SELECT
        date,
        provider,
        appName,
        'Offerwall' AS category,
        earnings / 1000000 AS revenue,
        clicks AS offerwallOpen,
        impressions AS adImpression,
        NULL AS uniqueAdImpression,
        conversions,
        dailyUniqueConversions,
        NULL AS uniqueClick,
        NULL AS click,
        NULL AS instructionClick,
        NULL AS networkConsentGiven,
        dailyUniqueViewers AS dau
    FROM L_STG_Tapjoy_AdStats
    UNION ALL
    SELECT
        date,
        provider,
        appStoreName AS appName,
        'Offerwall' AS category,
        publisherRevenue AS revenue,
        ofwContainerImpressions,
        offerImpressions,
        NULL AS uniqueAdImpression,
        offerConversions,
        NULL AS uniqueConversion,
        NULL AS uniqueClick,
        offerClicks,
        offerInfoClick,
        NULL AS networkConsentGiven,
        ofwUniqueUsers
    FROM L_STG_DigTur_OW_AdStats
) union_table
;
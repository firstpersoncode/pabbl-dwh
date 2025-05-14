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
        `dau` bigint(20) DEFAULT NULL,
        `network` varchar(200) DEFAULT NULL,
        `placement` varchar(200) DEFAULT NULL,
        KEY `idx_adnetwork_date` (`date`),
        KEY `idx_adnetwork_app_provider` (`appName`, `provider`)
	) ENGINE=InnoDB DEFAULT CHARSET=utf8;
'
);

-- Prepare and execute the dynamic statement
PREPARE stmt FROM @final_sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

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
    CASE 
        WHEN LOWER(category) LIKE 'reward%' THEN 'rewarded video' 
        ELSE LOWER(category)
    END AS category,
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
    dau,
    network,
    placement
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
        NULL AS dau,
        NULL AS network,
        NULL AS placement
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
        conversions AS conversions,
        NULL AS uniqueConversion,
        distinctClicks AS uniqueClick,
        grossClicks AS click,
        NULL AS instructionClick,
        NULL AS networkConsentGiven,
        NULL AS dau,
        NULL AS network,
        NULL AS placement
    FROM L_STG_Adgem_AdStats
    
    UNION ALL
    SELECT
        date,
        provider,
        appName,
        'Offerwall' AS category,
        ROUND(earnings / 1000000, 2) AS revenue,
        clicks AS offerwallOpen,
        impressions AS adImpression,
        NULL AS uniqueAdImpression,
        conversions AS conversions,
        dailyUniqueConversions AS uniqueConversion,
        NULL AS uniqueClick,
        NULL AS click,
        NULL AS instructionClick,
        NULL AS networkConsentGiven,
        dailyUniqueViewers AS dau,
        NULL AS network,
        NULL AS placement
    FROM L_STG_Tapjoy_AdStats
    
    UNION ALL
    SELECT
        date,
        provider,
        appStoreName AS appName,
        'Offerwall' AS category,
        publisherRevenue AS revenue,
        ofwContainerImpressions AS offerwallOpen,
        offerImpressions AS adImpression,
        NULL AS uniqueAdImpression,
        offerConversions AS conversions,
        NULL AS uniqueConversion,
        NULL AS uniqueClick,
        offerClicks AS click,
        offerInfoClick AS instructionClick,
        NULL AS networkConsentGiven,
        ofwUniqueUsers AS dau,
        NULL AS network,
        NULL AS placement
    FROM L_STG_DigTur_OW_AdStats
    
    UNION ALL
    SELECT
        date,
        provider,
        application AS appName,
        adFormat AS category,
        estimatedRevenue AS revenue,
        NULL AS offerwallOpen,
        impressions AS adImpression,
        NULL AS uniqueAdImpression,
        NULL AS conversions,
        NULL AS uniqueConversion,
        NULL AS uniqueClick,
        NULL AS click,
        NULL AS instructionClick,
        NULL AS networkConsentGiven,
        NULL AS dau,
        network,
        networkPlacement AS placement
    FROM L_STG_AppLovin_AdStats
    WHERE
        network NOT LIKE 'GOOGLE_AD_MANAGER%'
        AND network NOT LIKE 'ADMOB%'

    UNION ALL
    SELECT
        date,
        provider,
        appName,
        format AS category,
        ROUND(estimatedEarnings/1000000, 2) AS revenue,
        NULL AS offerwallOpen,
        impressions AS adImpression,
        NULL AS uniqueAdImpression,
        NULL AS conversions,
        NULL AS uniqueConversion,
        NULL AS uniqueClick,
        clicks AS click,
        NULL AS instructionClick,
        NULL AS networkConsentGiven,
        NULL AS dau,
        adSource AS network,
        adUnit AS placement
    FROM L_STG_AdMob_AdStats
    WHERE
        LOWER(adSource) NOT LIKE '%bidding%'
    
    UNION ALL
    SELECT
        date,
        provider,
        appName,
        'Offerwall' AS category,
        sumUsd AS revenue,
        NULL AS offerwallOpen,
        clicks AS adImpression,
        NULL AS uniqueAdImpression,
        completes - completesCancel AS conversions,
        NULL AS uniqueConversion,
        NULL AS uniqueClick,
        clicks AS click,
        NULL AS instructionClick,
        NULL AS networkConsentGiven,
        amountUsers AS dau,
        NULL AS network,
        NULL AS placement
    FROM L_STG_CPX_AdStats
) union_table
;
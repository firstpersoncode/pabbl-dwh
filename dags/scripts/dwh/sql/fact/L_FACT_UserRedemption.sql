-- Check if the table exists
SELECT COUNT(*) INTO @table_exists
FROM information_schema.tables
WHERE table_schema = 'PabblDWH'
  AND table_name = 'L_FACT_UserRedemption';

-- Truncate if exists and Create if not exists
SET @final_sql := IF(
    @table_exists > 0,
    'TRUNCATE TABLE PabblDWH.L_FACT_UserRedemption;',
    'CREATE TABLE `L_FACT_UserRedemption` (
	`date` date DEFAULT NULL,
	`partnerId` int(11) DEFAULT NULL,
	`partnerName` varchar(255) DEFAULT NULL,
	`productName` varchar(255) DEFAULT NULL,
	`supplierProductId` varchar(255) DEFAULT NULL,
	`statusId` int(11) DEFAULT NULL,
	`orderId` int(11) DEFAULT NULL,
	`couponId` int(11) DEFAULT NULL,
	`couponBatchId` int(11) DEFAULT NULL,
	`userId` int(11) DEFAULT NULL,
	`orderStatus` varchar(50) DEFAULT NULL,
	`redemptionStatus` varchar(50) DEFAULT NULL,
	`totalPoint` decimal(10,2) DEFAULT NULL,
	`totalPartnerPoint` decimal(10,2) DEFAULT NULL,
	`totalCost` decimal(10,2) DEFAULT NULL,
	`consumerValue` decimal(10,2) DEFAULT NULL,
	`currencyName` varchar(50) DEFAULT NULL,
	`shopName` varchar(255) DEFAULT NULL,
	`supplierName` varchar(255) DEFAULT NULL,
	KEY `idx_date` (`date`),
	KEY `idx_orderStatus` (`orderStatus`),
	KEY `idx_redemptionStatus` (`redemptionStatus`),
	KEY `idx_supplierName` (`supplierName`),
	KEY `idx_partnerName` (`partnerName`),
	KEY `idx_productName` (`productName`),
	KEY `idx_userId` (`userId`)
	) ENGINE=InnoDB DEFAULT CHARSET=utf8;'
);

-- Prepare and execute the dynamic statement
PREPARE stmt FROM @final_sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- Insert data into the table
INSERT INTO PabblDWH.L_FACT_UserRedemption
SELECT
	DATE(lsso.deliveryTime) AS date, 
	lssp.partnerId,
	lspp.title AS partnerName,
	lssp.title AS productName,
	lssp.supplierProductId,
	lsso.statusId,
	lsso.id AS orderId,
	lssc.id AS couponId,
	lsscb.id AS couponBatchId,
	lsso.userId,
	CASE lsso.statusId
		WHEN -1 THEN 'UNKNOWN'
		WHEN 0 THEN 'CANCELED'
		WHEN 1 THEN 'RESERVED'
		WHEN 2 THEN 'WAITING_PAYMENT'
		WHEN 3 THEN 'PAID_AND_DELIVERED'
		WHEN 4 THEN 'ANNULED'
		WHEN 5 THEN 'REFUNDED'
		WHEN 6 THEN 'ARCHIVED'
	END AS orderStatus,
	lssc.redemptionStatus,
	COALESCE(lsso.points, 0) AS totalPoint,
	COALESCE(lsso.partnerPoints, 0) AS totalPartnerPoint,
	COALESCE(lsscb.cost, 0) AS totalCost,
	COALESCE(CAST(lsscb.value AS DECIMAL), 0) AS consumerValue,
	lspc.name AS currencyName,
	lsss.title AS shopName,
	lsss2.title AS supplierName
FROM L_STG_S_Orders lsso
LEFT JOIN L_STG_S_Coupons lssc ON lssc.orderId = lsso.id
LEFT JOIN L_STG_S_CouponBatch lsscb ON lssc.batchId = lsscb.id
LEFT JOIN L_STG_S_Products lssp ON lssp.id = lsso.productId
LEFT JOIN L_STG_P_Partners lspp ON lssp.partnerId = lspp.id
LEFT JOIN L_STG_P_Users lspu ON lsso.userId = lspu.id
LEFT JOIN L_STG_S_Shops lsss ON lssc.shopId = lsss.id
LEFT JOIN L_STG_S_Shops lsss2 ON lsss.parentId = lsss2.id
LEFT JOIN L_STG_P_Currencies lspc ON lsso.currencyId = lspc.id
;
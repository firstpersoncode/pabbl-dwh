CREATE TABLE PabblDWH.L_FACT_UserRedemption_tmp AS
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

DROP TABLE IF EXISTS PabblDWH.L_FACT_UserRedemption
;

ALTER TABLE PabblDWH.L_FACT_UserRedemption_tmp RENAME TO L_FACT_UserRedemption
;

ALTER TABLE PabblDWH.L_FACT_UserRedemption
ADD INDEX idx_date (date),
ADD INDEX idx_orderStatus (orderStatus),
ADD INDEX idx_redemptionStatus (redemptionStatus),
ADD INDEX idx_supplierName (supplierName),
ADD INDEX idx_partnerName (partnerName),
ADD INDEX idx_productName (productName),
ADD INDEX idx_userId (userId)
;

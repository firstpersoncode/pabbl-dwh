SELECT 
    date, userId, orderId, couponId, couponBatchId
FROM PabblDWH.L_FACT_UserRedemption
GROUP BY date, userId, orderId, couponId, couponBatchId
HAVING COUNT(*) > 1
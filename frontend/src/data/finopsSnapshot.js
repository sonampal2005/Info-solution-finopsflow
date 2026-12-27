/*
 * Verified FinOpsFlow snapshot exported from DuckDB analytics marts & Day 16-18 pipeline
 * (2026-12-01 to 2026-12-14, INR currency). Ready to be replaced by FastAPI fetches in Week 3+.
 */

export const FINOPS_METADATA = {
  billingMonth: "2026-12",
  dateRange: { start: "2026-12-01", end: "2026-12-14" },
  currency: "INR",
  focusVersion: "1.0",
  dbtTestsPassed: 258,
  pipelineStatus: "verified",
};

export const DAILY_CLOUD_SPEND = [
  { date: "2026-12-01", awsCost: 22689.99, azureCost: 9773.79, totalCost: 32463.78, currency: "INR" },
  { date: "2026-12-02", awsCost: 22783.63, azureCost: 10161.95, totalCost: 32945.58, currency: "INR" },
  { date: "2026-12-03", awsCost: 22785.64, azureCost: 9994.19, totalCost: 32779.83, currency: "INR" },
  { date: "2026-12-04", awsCost: 22994.76, azureCost: 10876.89, totalCost: 33871.65, currency: "INR" },
  { date: "2026-12-05", awsCost: 21837.55, azureCost: 10486.99, totalCost: 32324.54, currency: "INR" },
  { date: "2026-12-06", awsCost: 23085.56, azureCost: 10444.31, totalCost: 33529.87, currency: "INR" },
  { date: "2026-12-07", awsCost: 21901.68, azureCost: 10445.53, totalCost: 32347.21, currency: "INR" },
  { date: "2026-12-08", awsCost: 22420.52, azureCost: 10307.42, totalCost: 32727.94, currency: "INR" },
  { date: "2026-12-09", awsCost: 21608.70, azureCost: 9750.07, totalCost: 31358.77, currency: "INR" },
  { date: "2026-12-10", awsCost: 41795.55, azureCost: 10348.98, totalCost: 52144.53, currency: "INR", anomaly: true },
  { date: "2026-12-11", awsCost: 22552.78, azureCost: 10285.82, totalCost: 32838.60, currency: "INR" },
  { date: "2026-12-12", awsCost: 21710.71, azureCost: 10230.98, totalCost: 31941.69, currency: "INR" },
  { date: "2026-12-13", awsCost: 21835.04, azureCost: 10150.09, totalCost: 31985.13, currency: "INR" },
  { date: "2026-12-14", awsCost: 22889.62, azureCost: 10101.65, totalCost: 32991.27, currency: "INR" },
];

export const DAILY_UNIT_ECONOMICS = [
  { date: "2026-12-01", totalCost: 32463.78, apiAllocatedCost: 12544.99, txAllocatedCost: 5551.96, analyticsAllocatedCost: 14366.83, activeUsers: 11990, premiumUsers: 2762, apiRequests: 1421681, transactions: 30105, costPerActiveUser: 2.707571, costPer1kApi: 8.824055, costPerTx: 0.184420, costPerPremiumUser: null },
  { date: "2026-12-02", totalCost: 32945.58, apiAllocatedCost: 12939.60, txAllocatedCost: 5071.30, analyticsAllocatedCost: 14934.68, activeUsers: 11826, premiumUsers: 2786, apiRequests: 1450240, transactions: 30231, costPerActiveUser: 2.785860, costPer1kApi: 8.922387, costPerTx: 0.167752, costPerPremiumUser: null },
  { date: "2026-12-03", totalCost: 32779.83, apiAllocatedCost: 12475.19, txAllocatedCost: 5184.53, analyticsAllocatedCost: 15120.11, activeUsers: 11914, premiumUsers: 2794, apiRequests: 1419866, transactions: 31130, costPerActiveUser: 2.751371, costPer1kApi: 8.786174, costPerTx: 0.166544, costPerPremiumUser: null },
  { date: "2026-12-04", totalCost: 33871.65, apiAllocatedCost: 13358.66, txAllocatedCost: 5386.44, analyticsAllocatedCost: 15126.55, activeUsers: 11903, premiumUsers: 2856, apiRequests: 1468779, transactions: 30394, costPerActiveUser: 2.845640, costPer1kApi: 9.095077, costPerTx: 0.177220, costPerPremiumUser: null },
  { date: "2026-12-05", totalCost: 32324.54, apiAllocatedCost: 12993.19, txAllocatedCost: 5149.92, analyticsAllocatedCost: 14181.43, activeUsers: 10191, premiumUsers: 2414, apiRequests: 1250504, transactions: 26733, costPerActiveUser: 3.171871, costPer1kApi: 10.390362, costPerTx: 0.192643, costPerPremiumUser: null },
  { date: "2026-12-06", totalCost: 33529.87, apiAllocatedCost: 13127.29, txAllocatedCost: 5163.52, analyticsAllocatedCost: 15239.06, activeUsers: 10484, premiumUsers: 2395, apiRequests: 1298412, transactions: 27236, costPerActiveUser: 3.198194, costPer1kApi: 10.110265, costPerTx: 0.189584, costPerPremiumUser: null },
  { date: "2026-12-07", totalCost: 32347.21, apiAllocatedCost: 12322.10, txAllocatedCost: 5186.80, analyticsAllocatedCost: 14838.31, activeUsers: 12400, premiumUsers: 2849, apiRequests: 1544275, transactions: 31151, costPerActiveUser: 2.608646, costPer1kApi: 7.979210, costPerTx: 0.166505, costPerPremiumUser: null },
  { date: "2026-12-08", totalCost: 32727.94, apiAllocatedCost: 12756.35, txAllocatedCost: 5566.06, analyticsAllocatedCost: 14405.53, activeUsers: 11964, premiumUsers: 2787, apiRequests: 1534517, transactions: 31751, costPerActiveUser: 2.735535, costPer1kApi: 8.312940, costPerTx: 0.175303, costPerPremiumUser: null },
  { date: "2026-12-09", totalCost: 31358.77, apiAllocatedCost: 12435.14, txAllocatedCost: 5003.10, analyticsAllocatedCost: 13920.53, activeUsers: 12537, premiumUsers: 2870, apiRequests: 1540226, transactions: 32114, costPerActiveUser: 2.501298, costPer1kApi: 8.073582, costPerTx: 0.155792, costPerPremiumUser: null },
  { date: "2026-12-10", totalCost: 52144.53, apiAllocatedCost: 12894.56, txAllocatedCost: 5306.66, analyticsAllocatedCost: 33943.31, activeUsers: 12127, premiumUsers: 2873, apiRequests: 1554261, transactions: 31896, costPerActiveUser: 4.299871, costPer1kApi: 8.296261, costPerTx: 0.166374, costPerPremiumUser: null },
  { date: "2026-12-11", totalCost: 32838.60, apiAllocatedCost: 13003.24, txAllocatedCost: 5421.81, analyticsAllocatedCost: 14413.55, activeUsers: 12638, premiumUsers: 2911, apiRequests: 1575076, transactions: 34062, costPerActiveUser: 2.598402, costPer1kApi: 8.255625, costPerTx: 0.159175, costPerPremiumUser: null },
  { date: "2026-12-12", totalCost: 31941.69, apiAllocatedCost: 12645.52, txAllocatedCost: 5014.79, analyticsAllocatedCost: 14281.38, activeUsers: 10699, premiumUsers: 2550, apiRequests: 1348779, transactions: 27358, costPerActiveUser: 2.985484, costPer1kApi: 9.375532, costPerTx: 0.183302, costPerPremiumUser: null },
  { date: "2026-12-13", totalCost: 31985.13, apiAllocatedCost: 12992.45, txAllocatedCost: 4988.42, analyticsAllocatedCost: 14004.26, activeUsers: 10911, premiumUsers: 2582, apiRequests: 1323895, transactions: 27859, costPerActiveUser: 2.931457, costPer1kApi: 9.813808, costPerTx: 0.179059, costPerPremiumUser: null },
  { date: "2026-12-14", totalCost: 32991.27, apiAllocatedCost: 12314.85, txAllocatedCost: 5359.53, analyticsAllocatedCost: 15316.89, activeUsers: 12825, premiumUsers: 2929, apiRequests: 1667564, transactions: 34080, costPerActiveUser: 2.572419, costPer1kApi: 7.384935, costPerTx: 0.157263, costPerPremiumUser: null },
];

export const PROVIDER_SUMMARY = [
  {
    provider: "AWS",
    publisher: "Amazon Web Services",
    accounts: 2,
    services: 5,
    lineItems: 84,
    totalCost: 332891.73,
    avgDailyCost: 23777.98,
    peakDailyCost: 41795.55,
    sharePct: 69.9,
    currency: "INR",
  },
  {
    provider: "Azure",
    publisher: "Microsoft",
    accounts: 2,
    services: 5,
    lineItems: 70,
    totalCost: 143358.66,
    avgDailyCost: 10239.90,
    peakDailyCost: 10876.89,
    sharePct: 30.1,
    currency: "INR",
  },
];

export const SERVICE_SPEND = [
  { provider: "AWS", serviceName: "AmazonEC2", serviceCategory: "Compute", lineItems: 28, totalCost: 233133.18, shareOfProviderPct: 70.03, currency: "INR" },
  { provider: "Azure", serviceName: "Virtual Machines", serviceCategory: "Compute", lineItems: 14, totalCost: 49732.50, shareOfProviderPct: 34.69, currency: "INR" },
  { provider: "AWS", serviceName: "AmazonRDS", serviceCategory: "Databases", lineItems: 14, totalCost: 48171.90, shareOfProviderPct: 14.47, currency: "INR" },
  { provider: "Azure", serviceName: "SQL Database", serviceCategory: "Databases", lineItems: 14, totalCost: 36781.80, shareOfProviderPct: 25.66, currency: "INR" },
  { provider: "Azure", serviceName: "Azure App Service", serviceCategory: "Web", lineItems: 14, totalCost: 31214.15, shareOfProviderPct: 21.77, currency: "INR" },
  { provider: "AWS", serviceName: "AmazonS3", serviceCategory: "Storage", lineItems: 14, totalCost: 29092.24, shareOfProviderPct: 8.74, currency: "INR" },
  { provider: "Azure", serviceName: "Storage", serviceCategory: "Storage", lineItems: 14, totalCost: 18010.99, shareOfProviderPct: 12.56, currency: "INR" },
  { provider: "AWS", serviceName: "AWSLambda", serviceCategory: "Compute", lineItems: 14, totalCost: 13335.91, shareOfProviderPct: 4.01, currency: "INR" },
  { provider: "AWS", serviceName: "AWSSupport", serviceCategory: "Other", lineItems: 14, totalCost: 9158.50, shareOfProviderPct: 2.75, currency: "INR" },
  { provider: "Azure", serviceName: "Bandwidth", serviceCategory: "Networking", lineItems: 14, totalCost: 7619.22, shareOfProviderPct: 5.31, currency: "INR" },
];

export const ACCOUNT_SPEND = [
  { provider: "AWS", accountId: "111122223333", services: 4, lineItems: 70, totalCost: 319555.82, shareOfProviderPct: 95.99, currency: "INR" },
  { provider: "Azure", accountId: "sub-prod-001", services: 4, lineItems: 56, totalCost: 125347.67, shareOfProviderPct: 87.44, currency: "INR" },
  { provider: "Azure", accountId: "sub-analytics-002", services: 1, lineItems: 14, totalCost: 18010.99, shareOfProviderPct: 12.56, currency: "INR" },
  { provider: "AWS", accountId: "222233334444", services: 1, lineItems: 14, totalCost: 13335.91, shareOfProviderPct: 4.01, currency: "INR" },
];

export const RESOURCE_DRIVERS = [
  { provider: "AWS", serviceName: "AmazonEC2", resourceId: "i-0f9e8d7c6b5a43210", businessUnit: "Data & Analytics", totalCost: 160647.48, note: "Dec 10 spike (2.92x baseline)" },
  { provider: "AWS", serviceName: "AmazonEC2", resourceId: "i-0a1b2c3d4e5f67890", businessUnit: "Core Platform & API", totalCost: 72485.70, note: "Steady core compute" },
  { provider: "Azure", serviceName: "Virtual Machines", resourceId: "vm-api-01", businessUnit: "Core Platform & API", totalCost: 49732.50, note: "Auth API compute" },
  { provider: "AWS", serviceName: "AmazonRDS", resourceId: "finops-prod-pg", businessUnit: "Commerce & Checkout", totalCost: 48171.90, note: "Transactional database" },
  { provider: "Azure", serviceName: "SQL Database", resourceId: "finopsdb", businessUnit: "Data & Analytics", totalCost: 36781.80, note: "Reporting SQL database" },
  { provider: "Azure", serviceName: "Azure App Service", resourceId: "asp-web-prod", businessUnit: "Core Platform & API", totalCost: 31214.15, note: "Customer web portal" },
  { provider: "AWS", serviceName: "AmazonS3", resourceId: "finopsflow-app-assets", businessUnit: "Shared (Tx Split)", totalCost: 29092.24, note: "Allocated by transactions" },
  { provider: "Azure", serviceName: "Storage", resourceId: "stfinopsraw", businessUnit: "Data & Analytics", totalCost: 18010.99, note: "Analytics raw lake" },
  { provider: "AWS", serviceName: "AWSLambda", resourceId: "api-router", businessUnit: "Core Platform & API", totalCost: 13335.91, note: "Orders API router" },
  { provider: "AWS", serviceName: "AWSSupport", resourceId: "Unallocated", businessUnit: "Shared (API Split)", totalCost: 9158.50, note: "Allocated by API requests" },
  { provider: "Azure", serviceName: "Bandwidth", resourceId: "Unallocated", businessUnit: "Shared (API Split)", totalCost: 7619.22, note: "Allocated by API requests" },
];

export const BUSINESS_UNIT_COSTS = [
  { businessUnit: "Data & Analytics", directCost: 215440.27, sharedCost: 8652.17, totalCost: 224092.44, sharePct: 47.05, color: "#6366f1" },
  { businessUnit: "Core Platform & API", directCost: 166768.26, sharedCost: 12034.86, totalCost: 178803.12, sharePct: 37.54, color: "#0ea5e9" },
  { businessUnit: "Commerce & Checkout", directCost: 48171.90, sharedCost: 25182.93, totalCost: 73354.83, sharePct: 15.40, color: "#10b981" },
];

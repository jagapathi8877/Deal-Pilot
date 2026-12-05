export const modules = [
  "Overview",
  "CRM",
  "Venues",
  "Calendar",
  "Packages",
  "Vendors",
  "Sales",
  "Profitability",
  "Operations",
  "Payments",
  "Approvals",
  "Monitoring",
  "Settings",
] as const;
export const money = (paise: number) =>
  new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    minimumFractionDigits: 0,
    maximumFractionDigits: 2,
  }).format(paise / 100);
export const months = [
  { name: "Aug", revenue: 18, cost: 14.5 },
  { name: "Sep", revenue: 24, cost: 18.5 },
  { name: "Oct", revenue: 32.5, cost: 25 },
  { name: "Nov", revenue: 42.8, cost: 32.3 },
];
export const pipeline = [
  ["Incoming enquiries", 186],
  ["Qualified leads", 112],
  ["Quotations generated", 76],
  ["Venue visits", 42],
  ["Confirmed bookings", 18],
] as const;

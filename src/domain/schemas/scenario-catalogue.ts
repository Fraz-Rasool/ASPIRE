type ValueType =
  "text" | "quantity" | "integer" | "rate" | "percentage" | "money" | "duration" | "date" | "level";

const field = (id: string, label: string, type: ValueType, hint: string) => ({
  id,
  label,
  type,
  hint,
});

export const scenarioCatalogue = {
  assumptions: {
    "Market and customers": [
      field(
        "expected-demand",
        "Expected Customer Demand",
        "quantity",
        "Estimated units or customers per period. Include the period in the scenario description.",
      ),
      field(
        "market-growth",
        "Market Growth Rate",
        "rate",
        "Expected percentage change. Negative values indicate decline.",
      ),
      field(
        "acquisition-cost",
        "Customer Acquisition Cost",
        "money",
        "Amount per new customer, with currency.",
      ),
      field(
        "conversion-rate",
        "Conversion Rate",
        "percentage",
        "Share of interested users who become customers.",
      ),
      field(
        "retention-rate",
        "Customer Retention Rate",
        "percentage",
        "Share of customers retained over the period.",
      ),
      field(
        "adoption-rate",
        "Product Adoption Rate",
        "percentage",
        "Share of the target market expected to adopt the offer.",
      ),
      field(
        "seasonal-demand",
        "Seasonal Demand",
        "text",
        "Describe seasonal changes and when they occur.",
      ),
    ],
    Financial: [
      field(
        "selling-price",
        "Selling Price",
        "money",
        "Expected selling price per unit or service.",
      ),
      field("unit-cost", "Cost per Unit", "money", "Expected cost of delivering one unit."),
      field(
        "monthly-costs",
        "Monthly Operating Costs",
        "money",
        "Total recurring costs per month.",
      ),
      field(
        "sales-volume",
        "Expected Sales Volume",
        "quantity",
        "Estimated sales. Include the period in the scenario description.",
      ),
      field(
        "expected-revenue",
        "Expected Revenue",
        "money",
        "Expected total revenue. Include the period in the scenario description.",
      ),
      field(
        "expected-margin",
        "Expected Profit Margin",
        "rate",
        "Expected margin. Negative values are allowed.",
      ),
      field(
        "inflation-rate",
        "Inflation Rate",
        "rate",
        "Expected percentage cost change over the period.",
      ),
    ],
    Operations: [
      field(
        "supplier-reliability",
        "Supplier Reliability",
        "level",
        "Expected consistency and availability.",
      ),
      field(
        "competitive-intensity",
        "Competitive Intensity",
        "level",
        "Expected level of competition.",
      ),
      field(
        "marketing-effectiveness",
        "Marketing Effectiveness",
        "level",
        "Expected effectiveness of the campaign.",
      ),
      field(
        "production-capacity",
        "Production Capacity",
        "quantity",
        "Expected units or services per period.",
      ),
    ],
  },
  constraints: {
    Financial: [
      field(
        "investment-budget",
        "Maximum Investment Budget",
        "money",
        "The total funds available for this decision.",
      ),
      field(
        "marketing-budget",
        "Marketing Budget Limit",
        "money",
        "Maximum spend on marketing activities.",
      ),
      field(
        "operating-expenses",
        "Maximum Operating Expenses",
        "money",
        "Maximum recurring business expenditure.",
      ),
      field(
        "minimum-margin",
        "Minimum Acceptable Profit Margin",
        "rate",
        "Lowest acceptable margin. Negative values are allowed.",
      ),
      field(
        "maximum-loss",
        "Maximum Acceptable Loss",
        "money",
        "Enter the loss limit as a positive amount.",
      ),
      field(
        "maximum-risk",
        "Maximum Acceptable Risk",
        "level",
        "Highest level of risk you can accept.",
      ),
    ],
    Time: [
      field("launch-deadline", "Launch Deadline", "date", "The latest acceptable launch date."),
      field(
        "project-duration",
        "Project Duration",
        "duration",
        "Time available to complete the project.",
      ),
      field(
        "break-even-deadline",
        "Break-even Deadline",
        "duration",
        "Time available to reach break-even.",
      ),
    ],
    "Market and geography": [
      field(
        "geographic-restriction",
        "Geographic Restriction",
        "text",
        "List the locations where you can operate.",
      ),
      field(
        "target-segment",
        "Target Customer Segment",
        "text",
        "Describe which customers you can serve.",
      ),
      field(
        "distribution-limits",
        "Distribution Limitations",
        "text",
        "Describe the channels you can use.",
      ),
    ],
    Operations: [
      field(
        "maximum-team-size",
        "Maximum Team Size",
        "integer",
        "Maximum number of people available.",
      ),
      field(
        "production-limit",
        "Production Capacity Limit",
        "quantity",
        "Maximum units or services you can deliver per period.",
      ),
      field(
        "supplier-limits",
        "Supplier Limitations",
        "text",
        "Describe availability or selection restrictions.",
      ),
      field(
        "storage-capacity",
        "Inventory or Storage Capacity",
        "quantity",
        "Maximum units you can store.",
      ),
      field(
        "technology-limits",
        "Technology Limitations",
        "text",
        "Describe infrastructure or technology limits.",
      ),
      field(
        "regulatory-requirements",
        "Regulatory Requirements",
        "text",
        "List applicable licensing or industry requirements.",
      ),
    ],
  },
};

export const contextTypes = ["Budget", "Market", "Timeline", "Operations", "Other"] as const;
export const levels = ["Low", "Medium", "High"] as const;
export type ContextSection = keyof typeof scenarioCatalogue;

export function contextField(section: ContextSection, id: string) {
  return Object.values(scenarioCatalogue[section])
    .flat()
    .find((item) => item.id === id);
}

export function contextLabel(section: ContextSection, id: string) {
  if (id === "Other") return section === "assumptions" ? "Custom Assumption" : "Custom Constraint";
  return contextField(section, id)?.label ?? id;
}

export function valueIssue(type: ValueType | undefined, value: string) {
  const number = /^-?\d+(?:\.\d+)?$/.test(value) ? Number(value) : NaN;
  switch (type) {
    case "integer":
      return Number.isSafeInteger(number) && number >= 0
        ? undefined
        : "Enter a nonnegative whole number.";
    case "quantity":
      return Number.isFinite(number) && number >= 0 ? undefined : "Enter a nonnegative quantity.";
    case "percentage":
      return number >= 0 && number <= 100 ? undefined : "Enter a percentage from 0 to 100.";
    case "rate":
      return Number.isFinite(number) ? undefined : "Enter a percentage, such as 8 or -5.";
    case "money": {
      const match = /^(\d+(?:\.\d{1,2})?) [A-Z]{3}$/.exec(value);
      return match && Number.isFinite(Number(match[1]))
        ? undefined
        : "Enter an amount and currency code, such as 500 PKR.";
    }
    case "duration": {
      const match = /^(\d+(?:\.\d+)?) (days?|weeks?|months?|years?)$/i.exec(value);
      return match && Number.isFinite(Number(match[1])) && Number(match[1]) > 0
        ? undefined
        : "Enter a positive duration, such as 6 months.";
    }
    case "date": {
      const date = new Date(value);
      return /^\d{4}-\d{2}-\d{2}$/.test(value) &&
        !Number.isNaN(date.getTime()) &&
        date.toISOString().slice(0, 10) === value
        ? undefined
        : "Enter a valid date.";
    }
    case "level":
      return levels.some((level) => level === value) ? undefined : "Choose Low, Medium or High.";
  }
}

export function displayContextValue(section: ContextSection, id: string, value: string) {
  const type = contextField(section, id)?.type;
  return type === "rate" || type === "percentage" ? `${value}%` : value;
}

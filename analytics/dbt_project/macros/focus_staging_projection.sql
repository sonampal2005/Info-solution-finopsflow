{% macro focus_staging_projection() %}
    -- Source lineage & audit keys
    cast(x_SourceRecordId as varchar) as source_record_id,
    cast(x_SourceFile as varchar) as source_file,

    -- Provider & billing account dimensions (permitted fallback on optional display name)
    cast(ProviderName as varchar) as provider_name,
    cast(PublisherName as varchar) as publisher_name,
    cast(BillingAccountId as varchar) as billing_account_id,
    coalesce(nullif(trim(cast(BillingAccountName as varchar)), ''), 'Unassigned') as billing_account_name,

    -- Standardized UTC billing & charge timestamps
    cast(BillingPeriodStart as timestamptz) as billing_period_start,
    cast(BillingPeriodEnd as timestamptz) as billing_period_end,
    cast(ChargePeriodStart as timestamptz) as charge_period_start,
    cast(ChargePeriodEnd as timestamptz) as charge_period_end,
    cast(timezone('UTC', ChargePeriodStart) as date) as billing_date,
    strftime(timezone('UTC', ChargePeriodStart), '%Y-%m') as billing_month,

    -- Charge classification & service taxonomy
    cast(ChargeCategory as varchar) as charge_category,
    nullif(trim(cast(ChargeDescription as varchar)), '') as charge_description,
    cast(ServiceName as varchar) as service_name,
    cast(ServiceCategory as varchar) as service_category,

    -- Resource attribution (permitted fallback for unallocated/account-level charges)
    coalesce(nullif(trim(cast(ResourceId as varchar)), ''), 'Unallocated') as resource_id,
    coalesce(nullif(trim(cast(ResourceType as varchar)), ''), 'Unassigned') as resource_type,

    -- Currencies & exact decimal financial metrics (unavailable List/Contracted remain NULL)
    upper(trim(cast(BillingCurrency as varchar))) as billing_currency,
    upper(trim(cast(PricingCurrency as varchar))) as pricing_currency,
    cast(BilledCost as decimal(18, 6)) as billed_cost,
    cast(EffectiveCost as decimal(18, 6)) as effective_cost,
    cast(ListCost as decimal(18, 6)) as list_cost,
    cast(ContractedCost as decimal(18, 6)) as contracted_cost,

    -- Usage & pricing quantities (NULL preserved where provider omits quantity)
    cast(PricingQuantity as decimal(18, 6)) as pricing_quantity,
    nullif(trim(cast(PricingUnit as varchar)), '') as pricing_unit,
    cast(ConsumedQuantity as decimal(18, 6)) as consumed_quantity,
    nullif(trim(cast(ConsumedUnit as varchar)), '') as consumed_unit
{% endmacro %}

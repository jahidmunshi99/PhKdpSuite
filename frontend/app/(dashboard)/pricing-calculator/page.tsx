"use client";

import { useEffect, useState } from "react";
import {
  Tile,
  TilesRow,
  Panel,
  PrimaryButton,
  SegmentedToggle,
  ErrorBanner,
  WarnBanner,
  TextField,
  SelectField,
  NumberField,
  RecentList,
} from "@/components/ui";
import { useSyncResource } from "@/lib/hooks";
import { useDefaultSettings } from "@/lib/settings";
import type { PricingCalculation, PricingSummary } from "@/lib/types";

export default function PricingCalculatorPage() {
  const { items, active, activeId, select, create, creating, formError } = useSyncResource<
    PricingCalculation,
    PricingSummary
  >("pricing");

  const [format, setFormat] = useState<"ebook" | "paperback" | "hardcover">("ebook");
  const [marketplace, setMarketplace] = useState("US");
  const [listPrice, setListPrice] = useState(5.99);
  const [royaltyOption, setRoyaltyOption] = useState<"70" | "35">("70");
  const [fileSizeMb, setFileSizeMb] = useState(1);
  const [pageCount, setPageCount] = useState(130);
  const [inkType, setInkType] = useState<"black" | "color">("black");
  const [trimSize, setTrimSize] = useState<"regular" | "large">("regular");
  const defaultSettings = useDefaultSettings();
  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setMarketplace(defaultSettings.marketplace);
  }, [defaultSettings]);

  async function handleCreate() {
    const body: Record<string, unknown> = {
      format,
      marketplace,
      list_price: listPrice,
      royalty_option: royaltyOption,
      trim_size: trimSize,
    };
    if (format === "ebook") {
      body.file_size_mb = fileSizeMb;
    } else {
      body.page_count = pageCount;
      body.ink_type = inkType;
    }
    await create(body);
  }

  const result = active?.result;

  return (
    <>
      <div>
        <div className="font-display font-extrabold text-[28px]">Pricing Calculator</div>
        <div className="text-sub text-sm mt-0.5">
          Work out your actual KDP royalty at a given list price, for any format and marketplace.
        </div>
      </div>

      <Panel title="Calculate">
        <div className="flex gap-4 flex-wrap items-end">
          <div className="flex flex-col gap-1.5">
            <span className="text-sub font-medium text-[13px]">Format</span>
            <SegmentedToggle
              value={format}
              onChange={setFormat}
              options={[
                { value: "ebook", label: "Ebook" },
                { value: "paperback", label: "Paperback" },
                { value: "hardcover", label: "Hardcover" },
              ]}
            />
          </div>
          <TextField label="Marketplace" value={marketplace} onChange={setMarketplace} placeholder="US" />
          <NumberField label="List price" value={listPrice} onChange={setListPrice} min={0.01} step={0.01} />
          <div className="flex flex-col gap-1.5">
            <span className="text-sub font-medium text-[13px]">Royalty option</span>
            <SegmentedToggle
              value={royaltyOption}
              onChange={setRoyaltyOption}
              options={[
                { value: "70", label: "70%" },
                { value: "35", label: "35%" },
              ]}
            />
          </div>
          {format === "ebook" ? (
            <NumberField label="File size (MB)" value={fileSizeMb} onChange={setFileSizeMb} min={0} step={0.1} />
          ) : (
            <>
              <NumberField label="Page count" value={pageCount} onChange={setPageCount} min={24} max={828} />
              <SelectField
                label="Ink"
                value={inkType}
                onChange={setInkType}
                options={[
                  { value: "black", label: "Black & white" },
                  { value: "color", label: "Color" },
                ]}
              />
              <SelectField
                label="Trim size"
                value={trimSize}
                onChange={setTrimSize}
                options={[
                  { value: "regular", label: "Regular" },
                  { value: "large", label: "Large" },
                ]}
              />
            </>
          )}
          <PrimaryButton onClick={handleCreate} disabled={creating}>
            {creating ? "Calculating…" : "Calculate"}
          </PrimaryButton>
        </div>
        {formError && (
          <div className="mt-3">
            <ErrorBanner>{formError}</ErrorBanner>
          </div>
        )}
      </Panel>

      <RecentList
        items={items}
        activeId={activeId}
        onSelect={select}
        render={(r) => (
          <>
            <span className="font-medium capitalize">{r.format}</span>
            <span className="flex items-center gap-3 text-[12.5px] text-sub">
              <span className="font-mono">{r.marketplace}</span>
              {r.list_price && <span className="font-mono">${r.list_price.toFixed(2)}</span>}
            </span>
          </>
        )}
      />

      {result && (
        <>
          <TilesRow>
            <Tile label="Royalty / sale" value={`$${result.royalty_per_sale.toFixed(2)}`} color="good" />
            <Tile label="Royalty rate" value={`${Math.round(result.royalty_rate * 100)}%`} />
            <Tile
              label={result.format === "ebook" ? "Delivery cost" : "Printing cost"}
              value={result.delivery_cost !== undefined ? `$${result.delivery_cost.toFixed(2)}` : result.printing_cost !== undefined ? `$${result.printing_cost.toFixed(2)}` : "—"}
            />
            <Tile label="Valid price range" value={`$${result.min_list_price.toFixed(2)}–$${result.max_list_price.toFixed(2)}`} />
          </TilesRow>

          {result.warnings?.map((w, i) => <WarnBanner key={i}>{w}</WarnBanner>)}

          {result.suggested_price_range && (
            <Panel title="Compared to the market">
              <div className="text-sm">
                Market median price: <span className="font-mono font-semibold">${result.market_median_price?.toFixed(2)}</span>{" "}
                → royalty there would be <span className="font-mono font-semibold">${result.royalty_at_market_median?.toFixed(2)}</span>.
                Suggested range: <span className="font-mono font-semibold">${result.suggested_price_range.low.toFixed(2)}–${result.suggested_price_range.high.toFixed(2)}</span>.
              </div>
            </Panel>
          )}
        </>
      )}

      {!active && items.length === 0 && (
        <div className="text-sub text-sm">Enter a price above to see your real royalty per sale.</div>
      )}
    </>
  );
}

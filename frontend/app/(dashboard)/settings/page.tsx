import { Panel } from "@/components/ui";

export default function SettingsPage() {
  return (
    <>
      <div>
        <div className="font-display font-extrabold text-[28px]">Settings</div>
        <div className="text-sub text-sm mt-0.5">
          App-wide configuration — reserved for AI integration and other settings.
        </div>
      </div>
      <Panel title="AI integration">
        <div className="text-sub text-sm">
          Not configured yet. This is where an AI provider (for description writing, title
          suggestions, etc.) will be connected once that&apos;s scoped.
        </div>
      </Panel>
      <Panel title="About">
        <div className="text-sub text-sm">Proghive KDP Suite · v1.0.0</div>
      </Panel>
    </>
  );
}

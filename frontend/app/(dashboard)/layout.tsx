import { Sidebar } from "@/components/sidebar";

export default function DashboardLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="min-h-screen flex flex-col md:flex-row">
      <Sidebar />
      <div className="flex-1 min-w-0 px-4 py-6 pt-20 md:px-10 md:py-8 md:pt-8 flex flex-col gap-5 overflow-x-hidden">
        {children}
      </div>
    </div>
  );
}

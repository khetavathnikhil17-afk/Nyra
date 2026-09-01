export default function DashboardLoading() {
  return (
    <div className="bg-background flex h-svh items-center justify-center">
      <div className="space-y-4 text-center">
        <div className="gold-gradient mx-auto flex size-12 items-center justify-center rounded-full shadow-md">
          <span className="text-lg font-bold text-white">N</span>
        </div>
        <div className="border-gold size-5 animate-spin rounded-full border-2 border-t-transparent" />
      </div>
    </div>
  );
}

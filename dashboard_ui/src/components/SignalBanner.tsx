import type { Overview } from "../api";

type Props = {
  overview: Overview;
};

export function SignalBanner({ overview }: Props) {
  return (
    <div className="signalBanner" role="status">
      <div className="signalBannerTitle">{overview.signal.ui_title}</div>
      <div className="signalBannerSub muted">{overview.signal.ui_subtitle}</div>
    </div>
  );
}

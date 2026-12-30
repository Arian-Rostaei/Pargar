Name:           pargar
Version:        %{?pargar_version}%{!?pargar_version:0.4.3}
Release:        1%{?dist}
Summary:        Options calculator and trade journal for Tehran, US and crypto options
License:        GPL-3.0-or-later
URL:            https://github.com/Arian-Rostaei/Pargar
Source0:        pargar-%{version}.tar.gz
BuildArch:      noarch
Requires:       python3 >= 3.10
Requires:       python3-gobject
Requires:       gtk4 >= 4.14
Requires:       libadwaita >= 1.5

%description
Offline options tool for the Tehran Stock Exchange, US equity options
and crypto options: Black-Scholes and American binomial prices, Greeks,
implied volatility, strategy payoff chart and P&L matrix, seller margin,
fees and a trade journal with realized profit after fees. Persian and
English interface.

%prep
%autosetup -n pargar-%{version}

%build

%install
sh packaging/install-tree.sh %{buildroot} %{_prefix}
rm -rf %{buildroot}%{_datadir}/licenses/pargar

%files
%license LICENSE
%{_bindir}/pargar
%{_datadir}/pargar/
%{_datadir}/applications/io.github.Arian_Rostaei.Pargar.desktop
%{_datadir}/metainfo/io.github.Arian_Rostaei.Pargar.metainfo.xml
%{_datadir}/icons/hicolor/scalable/apps/io.github.Arian_Rostaei.Pargar.svg

%changelog
* Wed Dec 30 2026 Arian Rostaei <Arian-Rostaei@users.noreply.github.com> - 0.4.3-1
- No freeze when switching market, currency or language (settings applied in place, pages built lazily)
* Tue Dec 29 2026 Arian Rostaei <Arian-Rostaei@users.noreply.github.com> - 0.4.2-1
- Smooth typing: debounced recalculation and saving, faster American pricing
* Tue Dec 29 2026 Arian Rostaei <Arian-Rostaei@users.noreply.github.com> - 0.4.1-1
- Today's exchange rate field on working pages, direct pair rates, round chart ticks
* Tue Dec 29 2026 Arian Rostaei <Arian-Rostaei@users.noreply.github.com> - 0.4.0-1
- Seven global markets, 13 display currencies, calendar spreads, what-if, tools page
* Tue Dec 29 2026 Arian Rostaei <Arian-Rostaei@users.noreply.github.com> - 0.3.0-1
- English interface, US and crypto options, display currency
* Mon Dec 28 2026 Arian Rostaei <Arian-Rostaei@users.noreply.github.com> - 0.1.2-1
- Packages for Fedora, Debian and Arch

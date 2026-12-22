<script lang="ts">
    import { base } from '$app/paths';
    import { onMount } from 'svelte';
    import { fetchCompanies, fetchValues, fetchSectors, voteForCompany, fetchVoteLeaderboard, fetchProductCategories, fetchProductsByCategory, fetchBrands } from '$lib/api';
    import { getGradeClass, computeOverallGrade, groupValues, buildFilterOptions, groupSlug, MIN_ISSUES_FOR_OVERALL } from '$lib/utils';
    import { searchScore } from '$lib/search';
    import type { Company, ValueDef, ValueGroup, Product, BrandMapping } from '$lib/types';
    import UserMenu from '$lib/UserMenu.svelte';
    import PersonalizationToggle from '$lib/PersonalizationToggle.svelte';
    import { loadUser, loadWeights, getWeights, isPersonalized } from '$lib/stores.svelte';

    let companies: Company[] = $state([]);
    let values: ValueDef[] = $state([]);
    let sectors: string[] = $state([]);
    let loading = $state(true);
    let error = $state('');

    // Voting state
    let votedTickers: Set<string> = $state(new Set());
    let showLeaderboard = $state(false);
    let leaderboard: {ticker: string, name: string, sector: string, vote_count: number}[] = $state([]);

    // Expanded card state
    let expandedTicker: string | null = $state(null);

    async function handleVote(ticker: string | null) {
        if (!ticker) return;
        try {
            await voteForCompany(ticker);
            votedTickers = new Set([...votedTickers, ticker]);
        } catch (e) {
            // silently fail
        }
    }

    function toggleExpand(ticker: string) {
        expandedTicker = expandedTicker === ticker ? null : ticker;
    }

    async function openLeaderboard() {
        leaderboard = await fetchVoteLeaderboard();
        showLeaderboard = true;
    }

    let search = $state('');
    let sectorFilter = $state('');
    let gradeFilter = $state('');
    let valueFilter = $state('');
    let sortDir: 'none' | 'asc' | 'desc' = $state('none');

    onMount(async () => {
        try {
            [companies, values, sectors] = await Promise.all([
                fetchCompanies(),
                fetchValues(),
                fetchSectors(),
            ]);
            // Products and brands for search load in the background (same sources as /shop)
            fetchProductCategories()
                .then(cats => Promise.all(cats.map(c => fetchProductsByCategory(c.category))))
                .then(ps => { products = ps.flat(); })
                .catch(() => { products = []; });
            fetchBrands().then(b => { brands = b; }).catch(() => { brands = []; });
            const user = await loadUser();
            if (user) await loadWeights();
        } catch (e) {
            error = 'Failed to load companies';
        } finally {
            loading = false;
        }
    });

    const activeWeights = $derived(isPersonalized() ? getWeights() : undefined);

    const filterOptions = $derived(buildFilterOptions(values));

    function getCompanyGroups(c: Company): ValueGroup[] {
        return groupValues(values, c.value_snapshots || [], activeWeights);
    }

    function getFilteredGroup(groups: ValueGroup[]): ValueGroup | null {
        if (!valueFilter) return null;
        return groups.find(g =>
            g.groupName === valueFilter ||
            g.values.some(v => v.slug === valueFilter)
        ) || null;
    }

    function isMatchingGroup(group: ValueGroup): boolean {
        if (!valueFilter) return false;
        return group.groupName === valueFilter ||
            group.values.some(v => v.slug === valueFilter);
    }

    function toggleSort() {
        if (sortDir === 'none') sortDir = 'desc';
        else if (sortDir === 'desc') sortDir = 'asc';
        else sortDir = 'none';
    }

    /** Get the highlighted score to display on the summary card (highest priority highlight) */
    function getHighlightedSnapshot(c: Company): ValueSnapshot | null {
        if (!c.value_snapshots || c.value_snapshots.length === 0) return null;
        const highlighted = c.value_snapshots
            .filter(s => s.highlight_on_card)
            .sort((a, b) => a.highlight_priority - b.highlight_priority);
        return highlighted[0] || null;
    }

    /** Build community attestations URL */
    function getAttestationsUrl(c: Company): string {
        if (c.website) {
            return `https://live.linkedtrust.us/wall?subject=${encodeURIComponent(c.website)}`;
        }
        return `https://live.linkedtrust.us/search/${encodeURIComponent(c.name)}`;
    }

    const filtered = $derived.by(() => {
        let result = companies.filter(c => {
            const matchSearch = !search ||
                c.name.toLowerCase().includes(search.toLowerCase()) ||
                (c.ticker && c.ticker.toLowerCase().includes(search.toLowerCase()));
            const matchSector = !sectorFilter || c.sector === sectorFilter;

            let matchGrade = true;
            if (gradeFilter) {
                const grade = valueFilter
                    ? getFilteredGroup(getCompanyGroups(c))?.grade
                    : computeOverallGrade(c, values, activeWeights);
                matchGrade = !!(grade && grade.startsWith(gradeFilter));
            }

            // Filter by group or ungrouped value slug
            let matchValue = true;
            if (valueFilter) {
                const groups = getCompanyGroups(c);
                matchValue = groups.some(g =>
                    g.groupName === valueFilter ||
                    g.values.some(v => v.slug === valueFilter)
                );
            }

            // Hide empty companies (no data) unless user is searching
            const hasData = c.value_snapshots && c.value_snapshots.length > 0;
            if (!hasData && !search) return false;

            return matchSearch && matchSector && matchGrade && matchValue;
        });

        if (sortDir !== 'none') {
            // With an issue picked, rank by that issue's grade alone. Otherwise companies with an
            // overall grade come first (F last when best-first, first when worst-first), and
            // companies graded on too few issues for an overall grade follow in both directions.
            const dir = sortDir === 'desc' ? 1 : -1;
            const keys = new Map(result.map(c => {
                const groups = getCompanyGroups(c);
                if (valueFilter) {
                    const g = getFilteredGroup(groups);
                    return [c, { ranked: !!g, f: g?.grade === 'F', score: g?.score ?? 0 }];
                }
                const overall = computeOverallGrade(c, values, activeWeights);
                const avg = groups.length ? groups.reduce((sum, g) => sum + g.score, 0) / groups.length : 0;
                return [c, { ranked: !!overall, f: overall === 'F', score: avg }];
            }));
            result = [...result].sort((a, b) => {
                const ka = keys.get(a)!, kb = keys.get(b)!;
                if (ka.ranked !== kb.ranked) return ka.ranked ? -1 : 1;
                if (ka.f !== kb.f) return (ka.f ? 1 : -1) * dir;
                return (kb.score - ka.score) * dir;
            });
        }

        return result;
    });

    const FEATURED_TICKERS = new Set([
        'COST', 'WMT', 'AMZN', 'AAPL', 'TGT', 'GOOGL', 'AAL', 'UAL',
        'T', 'VZ', 'EL', 'BAC', 'KO', 'DELL', 'DIS', 'HPQ', 'XOM', 'GPS', 'V'
    ]);
    const FEATURED_NAMES = new Set(['Avon']);

    function isFeatured(c: Company): boolean {
        return (!!c.ticker && FEATURED_TICKERS.has(c.ticker)) ||
               FEATURED_NAMES.has(c.name);
    }

    // Search also matches products and brands; each result links to its parent company's page
    let products: Product[] = $state([]);
    let brands: BrandMapping[] = $state([]);
    const PRODUCTS_SHOWN = 8;
    let showAllProducts = $state(false);
    $effect(() => { search; showAllProducts = false; });

    const companyByName = $derived(new Map(companies.map(c => [c.name, c])));
    const needle = $derived(search.trim().toLowerCase());
    const words = $derived(needle.split(/\s+/).filter(Boolean));

    // Companies without a ticker link by id; brand mappings carry no id, so look it up by name
    function companyHref(name: string, ticker: string | null, id?: number): string | undefined {
        const key = ticker || id || companyByName.get(name)?.id;
        return key ? `${base}/company/${key}` : undefined;
    }

    function ownerGrade(name: string): string | null {
        const c = companyByName.get(name);
        return c ? computeOverallGrade(c, values, activeWeights) : null;
    }

    // Same as /shop: a brand can have more than one owner (Cheerios: General Mills and Nestlé);
    // its grade is the average of its graded owners' grades, and its products carry that grade.
    const FINE_GRADES = ['F', 'D-', 'D', 'D+', 'C-', 'C', 'C+', 'B-', 'B', 'B+', 'A-', 'A', 'A+'];
    function fineRank(g: string | null): number {
        return g ? FINE_GRADES.indexOf(g) + 1 : 0;
    }
    type Owner = { name: string; href: string | undefined };
    const ownersByBrand = $derived.by(() => {
        const m = new Map<string, Owner[]>();
        for (const b of [...products, ...brands]) {
            const list = m.get(b.brand_name) || [];
            if (!list.some(o => o.name === b.company_name)) {
                list.push({ name: b.company_name,
                    href: companyHref(b.company_name, b.company_ticker, 'company_id' in b ? b.company_id : undefined) });
            }
            m.set(b.brand_name, list);
        }
        return m;
    });
    function brandGrade(brand: string): string | null {
        const ranks = (ownersByBrand.get(brand) || []).map(o => fineRank(ownerGrade(o.name))).filter(r => r > 0);
        if (!ranks.length) return null;
        return FINE_GRADES[Math.round(ranks.reduce((a, b) => a + b, 0) / ranks.length) - 1];
    }

    const productResults = $derived(words.length
        ? products
            .map(p => ({ p, s: searchScore(words, needle, p.name, p.brand_name,
                [p.company_name, p.category.replace(/_/g, ' '), p.product_type].filter(Boolean).join(' ')) }))
            .filter(r => r.s > 0)
            .sort((a, b) => b.s - a.s)
            .map(r => r.p)
        : []);

    // One row per brand; a brand with a single owner of the same name is already a company card
    const brandResults = $derived(words.length
        ? [...ownersByBrand.entries()]
            .filter(([brand, owners]) => !(owners.length === 1 && owners[0].name.toLowerCase() === brand.toLowerCase()))
            .map(([brand, owners]) => ({ brand, owners, s: searchScore(words, needle, brand, '', '') }))
            .filter(r => r.s > 0)
            .sort((a, b) => b.s - a.s)
        : []);

    // Brands first (Dec 18 meeting): the first page leads with brand names, and each company card lists its brands
    const brandsByCompany = $derived.by(() => {
        const m = new Map<string, string[]>();
        for (const b of brands) {
            const list = m.get(b.company_name) || [];
            if (!list.includes(b.brand_name)) list.push(b.brand_name);
            m.set(b.company_name, list);
        }
        for (const list of m.values()) list.sort((a, b) => a.localeCompare(b));
        return m;
    });
    const CARD_BRANDS = 5;

    // "Check a brand": brands grouped by their owner's grade letter, one brand per company first,
    // brands that have products on the site first (they are the best-known ones)
    const SHOWCASE_PER_GRADE = 12;
    const SHOWCASE_LETTERS = ['A', 'B', 'C', 'D', 'F'];
    type ShowcaseBrand = { brand: string; owner: string; href: string | undefined; grade: string };
    const brandShowcase = $derived.by(() => {
        const withProducts = new Set(products.map(p => p.brand_name));
        const candidates: ShowcaseBrand[] = [];
        for (const [brand, owners] of ownersByBrand) {
            if (owners.length !== 1 || owners[0].name.toLowerCase() === brand.toLowerCase()) continue;
            const grade = brandGrade(brand);
            if (grade) candidates.push({ brand, owner: owners[0].name, href: owners[0].href, grade });
        }
        candidates.sort((a, b) =>
            Number(withProducts.has(b.brand)) - Number(withProducts.has(a.brand)) ||
            fineRank(b.grade) - fineRank(a.grade) ||
            a.brand.localeCompare(b.brand));
        return SHOWCASE_LETTERS.map(letter => {
            const pool = candidates.filter(c => c.grade.startsWith(letter));
            const picked: ShowcaseBrand[] = [];
            const owners = new Set<string>();
            for (const pass of [0, 1, 2]) {
                for (const c of pool) {
                    if (picked.length >= SHOWCASE_PER_GRADE) break;
                    if (picked.includes(c) || (pass === 0 && owners.has(c.owner))) continue;
                    if (pass === 1 && picked.filter(x => x.owner === c.owner).length >= 2) continue;
                    picked.push(c); owners.add(c.owner);
                }
            }
            return { letter, total: pool.length, brands: picked };
        }).filter(r => r.brands.length);
    });
    const brandCount = $derived(new Set(brands.map(b => b.brand_name)).size);

    const hasActiveFilters = $derived(!!search || !!sectorFilter || !!gradeFilter || !!valueFilter);
</script>

<header class="page-header-banner" style="--banner-bg: url('{base}/banner-tree.jpg')">
    <div class="header-top">
        <div class="header-stats">
            {#if !loading && !error}
                <span>{filtered.length} Companies</span>
                <span>{filterOptions.length} Values</span>
                <span>{sectors.length} Sectors</span>
            {/if}
        </div>
        <UserMenu />
    </div>
    <h1>Alonovo</h1>
    <p class="tagline">Know before you buy. Know before you invest.</p>
    <p class="tagline">
        Joint project of
        <a href="https://linkedtrust.us" target="_blank" rel="noreferrer">LinkedTrust</a>
        and
        <a href="https://civ.works" target="_blank" rel="noreferrer">Civic Works</a>
    </p>
    <div class="header-bottom-right">
        <PersonalizationToggle />
    </div>
</header>

<main>
    {#if loading}
        <div class="loading">Loading companies...</div>
    {:else if error}
        <div class="error">{error}</div>
    {:else}
        <div class="filters">
            <input type="text" placeholder="Search companies, brands, products..." bind:value={search} />
            <select bind:value={sectorFilter}>
                <option value="">All Sectors</option>
                {#each sectors as sector}
                    <option value={sector}>{sector}</option>
                {/each}
            </select>
            <select bind:value={valueFilter}>
                <option value="">All Values</option>
                {#each filterOptions as opt}
                    {#if opt.children.length > 0}
                        <optgroup label={opt.label}>
                            <option value={opt.key}>All {opt.label}</option>
                            {#each opt.children as child}
                                <option value={child.key}>&nbsp;&nbsp;{child.label}</option>
                            {/each}
                        </optgroup>
                    {:else}
                        <option value={opt.key}>{opt.label}</option>
                    {/if}
                {/each}
            </select>
            {#if valueFilter}
                {@const active = filterOptions.find(o => o.key === valueFilter || o.children.some(c => c.key === valueFilter))}
                {#if active}
                    <a class="value-page-link" href="{base}/values/{active.slug}">About {active.label} &rarr;</a>
                {/if}
            {/if}
            <select bind:value={gradeFilter}>
                <option value="">All Grades</option>
                <option value="A">A grades</option>
                <option value="B">B grades</option>
                <option value="C">C grades</option>
                <option value="D">D grades</option>
                <option value="F">F grade</option>
            </select>
            <button class="sort-btn" onclick={toggleSort} title="Sort by grade">
                {#if sortDir === 'none'}
                    Grade ↕
                {:else if sortDir === 'desc'}
                    Best first ↓
                {:else}
                    Worst first ↑
                {/if}
            </button>
        </div>

        {#if brandResults.length || productResults.length}
            <section class="search-matches">
                {#if brandResults.length}
                    <h2 class="section-heading">Brands</h2>
                    <ul class="match-list">
                        {#each brandResults as b}
                            {@const g = brandGrade(b.brand)}
                            <li>
                                {#if b.owners.length === 1}
                                    <a class="match-row" href={b.owners[0].href}>
                                        <span class="match-main">
                                            <span class="match-name">{b.brand}</span>
                                            <span class="match-owner">Owned by {b.owners[0].name}</span>
                                        </span>
                                        {#if g}
                                            <span class="grade-badge match-grade {getGradeClass(g)}">{g}</span>
                                        {:else}
                                            <span class="match-ungraded">Not graded yet</span>
                                        {/if}
                                    </a>
                                {:else}
                                    <div class="match-row">
                                        <span class="match-main">
                                            <span class="match-name">{b.brand}</span>
                                            <span class="match-owner">Owned by {#each b.owners as o, i}{i ? ' · ' : ''}{#if o.href}<a href={o.href}>{o.name}</a>{:else}{o.name}{/if}{/each}</span>
                                        </span>
                                        {#if g}
                                            <span class="grade-badge match-grade {getGradeClass(g)}" title="Average of its owners' grades">{g}</span>
                                        {:else}
                                            <span class="match-ungraded">Not graded yet</span>
                                        {/if}
                                    </div>
                                {/if}
                            </li>
                        {/each}
                    </ul>
                {/if}
                {#if productResults.length}
                    <h2 class="section-heading">Products</h2>
                    <ul class="match-list">
                        {#each showAllProducts ? productResults : productResults.slice(0, PRODUCTS_SHOWN) as p}
                            {@const g = brandGrade(p.brand_name)}
                            <li>
                                <a class="match-row" href={companyHref(p.company_name, p.company_ticker, p.company_id)}>
                                    <span class="match-main">
                                        <span class="match-name">{p.name}</span>
                                        <span class="match-owner">{p.brand_name} · {p.company_name}{#if p.typical_price}{' · '}${Number(p.typical_price).toFixed(2)}{/if}</span>
                                    </span>
                                    {#if g}
                                        <span class="grade-badge match-grade {getGradeClass(g)}">{g}</span>
                                    {:else}
                                        <span class="match-ungraded">Not graded yet</span>
                                    {/if}
                                </a>
                            </li>
                        {/each}
                    </ul>
                    {#if !showAllProducts && productResults.length > PRODUCTS_SHOWN}
                        <button class="sort-btn" onclick={() => showAllProducts = true}>Show all {productResults.length} products</button>
                    {/if}
                {/if}
                {#if filtered.length}
                    <h2 class="section-heading">Companies</h2>
                {/if}
            </section>
        {/if}

        {#if !hasActiveFilters && brandShowcase.length}
            <section class="brand-showcase">
                <h2 class="section-heading">Check a brand</h2>
                <p class="showcase-sub">Every brand gets its owner's grade. Type any brand in the search box, or
                    <a href="{base}/brands">see all {brandCount.toLocaleString()} brands A to Z &rarr;</a></p>
                {#each brandShowcase as row}
                    <div class="showcase-row">
                        <span class="grade-badge showcase-letter {getGradeClass(row.letter)}">{row.letter}</span>
                        <ul class="showcase-brands">
                            {#each row.brands as b}
                                <li><a class="brand-chip" href={b.href} title="{b.brand} is owned by {b.owner}: {b.grade}">
                                    <span class="chip-brand">{b.brand}</span>
                                    <span class="chip-owner">{b.owner}</span>
                                </a></li>
                            {/each}
                        </ul>
                    </div>
                {/each}
            </section>
        {/if}

        {#if !hasActiveFilters}
            {@const featuredList = filtered.filter(c => isFeatured(c))}
            {@const restList = filtered.filter(c => !isFeatured(c))}
            {#if featuredList.length > 0}
                <h2 class="section-heading">Featured Companies</h2>
                <div class="company-grid">
                    {#each featuredList as company}
                        {@const groups = getCompanyGroups(company)}
                        {@const issue = getFilteredGroup(groups)}
                        {@const overall = computeOverallGrade(company, values, activeWeights)}
                        {@const highlighted = getHighlightedSnapshot(company)}
                        {@const isExpanded = expandedTicker === (company.ticker || company.id)}
                        <div class="company-card" class:expanded={isExpanded} onclick={() => toggleExpand(company.ticker || company.id)} role="button" tabindex="0" onkeydown={(e) => e.key === 'Enter' && toggleExpand(company.ticker || company.id)}>
                            <div class="card-header">
                                <div>
                                    <h3 class="company-name">{company.name}</h3>
                                    {#if company.ticker}
                                        <span class="company-ticker">{company.ticker}</span>
                                    {/if}
                                </div>
                                <div class="grade-stack">
                                    {#if issue}
                                        <div class="grade-badge {getGradeClass(issue.grade)}" title="{issue.groupName} grade">{issue.grade}</div>
                                        <span class="grade-overall-sub">{issue.groupName}</span>
                                    {:else if overall}
                                        <div class="grade-badge {getGradeClass(overall)}">{overall}</div>
                                    {:else if groups.length}
                                        <span class="grade-few-issues" title="An overall grade needs at least {MIN_ISSUES_FOR_OVERALL} issues. Open the card to see each issue's grade.">Graded on {groups.length} {groups.length === 1 ? 'issue' : 'issues'}</span>
                                    {/if}
                                </div>
                            </div>
                            {#if (brandsByCompany.get(company.name) || []).length}
                                <div class="card-brands"><span class="card-brands-label">Brands:</span> {(brandsByCompany.get(company.name) || []).slice(0, CARD_BRANDS).join(', ')}{#if (brandsByCompany.get(company.name) || []).length > CARD_BRANDS}<span class="card-brands-more">{' '}+{(brandsByCompany.get(company.name) || []).length - CARD_BRANDS} more</span>{/if}</div>
                            {/if}
                            {#if highlighted}
                                <div class="card-highlight">
                                    <span class="highlight-label">{highlighted.value_name}:</span>
                                    <span class="highlight-value">{highlighted.display_text}</span>
                                </div>
                            {/if}
                            <div class="community-link">
                                <a href={getAttestationsUrl(company)} target="_blank" rel="noreferrer" onclick={(e) => e.stopPropagation()}>
                                    Community attestations &rarr;
                                </a>
                            </div>
                            {#if isExpanded}
                                <div class="card-expanded" onclick={(e) => e.stopPropagation()}>
                                    {#if groups.length > 0}
                                        <div class="highlights">
                                            {#each groups as group}
                                                <a href="{base}/company/{company.ticker || company.id}#{groupSlug(group.groupName)}" onclick={(e) => e.stopPropagation()} class="highlight {getGradeClass(group.grade)}" class:highlight-active={isMatchingGroup(group)} class:highlight-dim={valueFilter && !isMatchingGroup(group)} title="See {group.groupName} sources for {company.name}">
                                                    <span class="highlight-text">{group.groupName}</span>
                                                    <span class="highlight-grade">{group.grade}</span>
                                                </a>
                                            {/each}
                                        </div>
                                    {/if}
                                    {#if company.badges && company.badges.length > 0}
                                        <div class="badges">
                                            {#each company.badges as badge}
                                                <span class="badge badge-{badge.type}">{badge.label}</span>
                                            {/each}
                                        </div>
                                    {/if}
                                </div>
                            {:else}
                                <div class="expand-hint">Click to {groups.length > 0 ? 'see more grades' : 'learn more'}</div>
                            {/if}
                        </div>
                    {/each}
                </div>

                <h2 class="section-heading">All Companies</h2>
            {/if}
            <div class="company-grid">
                {#each restList as company}
                    {@const groups = getCompanyGroups(company)}
                    {@const issue = getFilteredGroup(groups)}
                    {@const overall = computeOverallGrade(company, values, activeWeights)}
                    {@const highlighted = getHighlightedSnapshot(company)}
                    {@const isExpanded = expandedTicker === (company.ticker || company.id)}
                    <div class="company-card" class:expanded={isExpanded} onclick={() => toggleExpand(company.ticker || company.id)} role="button" tabindex="0" onkeydown={(e) => e.key === 'Enter' && toggleExpand(company.ticker || company.id)}>
                        <div class="card-header">
                            <div>
                                <h3 class="company-name">{company.name}</h3>
                                {#if company.ticker}
                                    <span class="company-ticker">{company.ticker}</span>
                                {/if}
                            </div>
                            <div class="grade-stack">
                                {#if issue}
                                    <div class="grade-badge {getGradeClass(issue.grade)}" title="{issue.groupName} grade">{issue.grade}</div>
                                    <span class="grade-overall-sub">{issue.groupName}</span>
                                {:else if overall}
                                    <div class="grade-badge {getGradeClass(overall)}">{overall}</div>
                                {:else if groups.length}
                                    <span class="grade-few-issues" title="An overall grade needs at least {MIN_ISSUES_FOR_OVERALL} issues. Open the card to see each issue's grade.">Graded on {groups.length} {groups.length === 1 ? 'issue' : 'issues'}</span>
                                {/if}
                            </div>
                        </div>
                        {#if (brandsByCompany.get(company.name) || []).length}
                            <div class="card-brands"><span class="card-brands-label">Brands:</span> {(brandsByCompany.get(company.name) || []).slice(0, CARD_BRANDS).join(', ')}{#if (brandsByCompany.get(company.name) || []).length > CARD_BRANDS}<span class="card-brands-more">{' '}+{(brandsByCompany.get(company.name) || []).length - CARD_BRANDS} more</span>{/if}</div>
                        {/if}
                        {#if highlighted}
                            <div class="card-highlight">
                                <span class="highlight-label">{highlighted.value_name}:</span>
                                <span class="highlight-value">{highlighted.display_text}</span>
                            </div>
                        {/if}
                        <div class="community-link">
                            <a href={getAttestationsUrl(company)} target="_blank" rel="noreferrer" onclick={(e) => e.stopPropagation()}>
                                Community attestations &rarr;
                            </a>
                        </div>
                        {#if isExpanded}
                            <div class="card-expanded" onclick={(e) => e.stopPropagation()}>
                                {#if groups.length > 0}
                                    <div class="highlights">
                                        {#each groups as group}
                                            <a href="{base}/company/{company.ticker || company.id}#{groupSlug(group.groupName)}" onclick={(e) => e.stopPropagation()} class="highlight {getGradeClass(group.grade)}" class:highlight-active={isMatchingGroup(group)} class:highlight-dim={valueFilter && !isMatchingGroup(group)} title="See {group.groupName} sources for {company.name}">
                                                <span class="highlight-text">{group.groupName}</span>
                                                <span class="highlight-grade">{group.grade}</span>
                                            </a>
                                        {/each}
                                    </div>
                                {/if}
                                {#if company.badges && company.badges.length > 0}
                                    <div class="badges">
                                        {#each company.badges as badge}
                                            <span class="badge badge-{badge.type}">{badge.label}</span>
                                        {/each}
                                    </div>
                                {/if}
                            </div>
                        {:else}
                            <div class="expand-hint">Click to {groups.length > 0 ? 'see more grades' : 'learn more'}</div>
                        {/if}
                    </div>
                {/each}
            </div>
        {:else}
            <div class="company-grid">
                {#each filtered as company}
                    {@const groups = getCompanyGroups(company)}
                    {@const issue = getFilteredGroup(groups)}
                    {@const overall = computeOverallGrade(company, values, activeWeights)}
                    {@const highlighted = getHighlightedSnapshot(company)}
                    {@const isExpanded = expandedTicker === (company.ticker || company.id)}
                    <div class="company-card" class:expanded={isExpanded} onclick={() => toggleExpand(company.ticker || company.id)} role="button" tabindex="0" onkeydown={(e) => e.key === 'Enter' && toggleExpand(company.ticker || company.id)}>
                        <div class="card-header">
                            <div>
                                <h3 class="company-name">{company.name}</h3>
                                {#if company.ticker}
                                    <span class="company-ticker">{company.ticker}</span>
                                {/if}
                            </div>
                            <div class="grade-stack">
                                {#if issue}
                                    <div class="grade-badge {getGradeClass(issue.grade)}" title="{issue.groupName} grade">{issue.grade}</div>
                                    <span class="grade-overall-sub">{issue.groupName}</span>
                                {:else if overall}
                                    <div class="grade-badge {getGradeClass(overall)}">{overall}</div>
                                {:else if groups.length}
                                    <span class="grade-few-issues" title="An overall grade needs at least {MIN_ISSUES_FOR_OVERALL} issues. Open the card to see each issue's grade.">Graded on {groups.length} {groups.length === 1 ? 'issue' : 'issues'}</span>
                                {/if}
                            </div>
                        </div>
                        {#if (brandsByCompany.get(company.name) || []).length}
                            <div class="card-brands"><span class="card-brands-label">Brands:</span> {(brandsByCompany.get(company.name) || []).slice(0, CARD_BRANDS).join(', ')}{#if (brandsByCompany.get(company.name) || []).length > CARD_BRANDS}<span class="card-brands-more">{' '}+{(brandsByCompany.get(company.name) || []).length - CARD_BRANDS} more</span>{/if}</div>
                        {/if}
                        {#if highlighted}
                            <div class="card-highlight">
                                <span class="highlight-label">{highlighted.value_name}:</span>
                                <span class="highlight-value">{highlighted.display_text}</span>
                            </div>
                        {/if}
                        <div class="community-link">
                            <a href={getAttestationsUrl(company)} target="_blank" rel="noreferrer" onclick={(e) => e.stopPropagation()}>
                                Community attestations &rarr;
                            </a>
                        </div>
                        {#if isExpanded}
                            <div class="card-expanded" onclick={(e) => e.stopPropagation()}>
                                {#if groups.length > 0}
                                    <div class="highlights">
                                        {#each groups as group}
                                            <a href="{base}/company/{company.ticker || company.id}#{groupSlug(group.groupName)}" onclick={(e) => e.stopPropagation()} class="highlight {getGradeClass(group.grade)}" class:highlight-active={isMatchingGroup(group)} class:highlight-dim={valueFilter && !isMatchingGroup(group)} title="See {group.groupName} sources for {company.name}">
                                                <span class="highlight-text">{group.groupName}</span>
                                                <span class="highlight-grade">{group.grade}</span>
                                            </a>
                                        {/each}
                                    </div>
                                {/if}
                                {#if company.badges && company.badges.length > 0}
                                    <div class="badges">
                                        {#each company.badges as badge}
                                            <span class="badge badge-{badge.type}">{badge.label}</span>
                                        {/each}
                                    </div>
                                {/if}
                            </div>
                        {:else}
                            <div class="expand-hint">Click to {groups.length > 0 ? 'see more grades' : 'learn more'}</div>
                        {/if}
                    </div>
                {/each}
            </div>
        {/if}

        <div class="backlog-link">
            <button class="backlog-btn" onclick={openLeaderboard}>
                View data request backlog
            </button>
        </div>
    {/if}
</main>

{#if showLeaderboard}
    <!-- svelte-ignore a11y_click_events_have_key_events -->
    <!-- svelte-ignore a11y_no_static_element_interactions -->
    <div class="modal-overlay" onclick={() => showLeaderboard = false}>
        <!-- svelte-ignore a11y_click_events_have_key_events -->
        <!-- svelte-ignore a11y_no_static_element_interactions -->
        <div class="modal" onclick={(e) => e.stopPropagation()}>
            <div class="modal-header">
                <h2>Data Request Backlog</h2>
                <button class="modal-close" onclick={() => showLeaderboard = false}>&times;</button>
            </div>
            <p class="modal-desc">Companies ranked by community votes. Upvoting helps us prioritize which companies to research next.</p>
            {#if leaderboard.length === 0}
                <p class="modal-empty">No votes yet. Vote on company cards to prioritize data collection!</p>
            {:else}
                <div class="leaderboard">
                    {#each leaderboard as entry, i}
                        <div class="leaderboard-row">
                            <span class="leaderboard-rank">#{i + 1}</span>
                            <div class="leaderboard-info">
                                <span class="leaderboard-name">{entry.name}</span>
                                <span class="leaderboard-sector">{entry.sector}</span>
                            </div>
                            <span class="leaderboard-votes">{entry.vote_count} vote{entry.vote_count === 1 ? '' : 's'}</span>
                        </div>
                    {/each}
                </div>
            {/if}
        </div>
    </div>
{/if}

<footer>
    <p>Data sources: <a href="https://www.opensecrets.org" target="_blank">OpenSecrets</a>,
    <a href="https://www.bbfaw.com" target="_blank">BBFAW</a>,
    <a href="https://www.eggtrack.com" target="_blank">EggTrack</a>,
    <a href="https://www.usaspending.gov" target="_blank">USASpending</a>, and more</p>
    <p><strong>Alonovo</strong> - Guiding capital toward ethical companies</p>
    <p><a href="{base}/about">About</a> &middot; <a href="{base}/viz">Visualizations</a> &middot; <a href="{base}/list">The Alonovo List</a> &middot; <a href="{base}/brands">Brands A to Z</a> &middot; <a href="{base}/admin/browse/">Browse the data</a></p>
    <p class="photo-credit">Photo by <a href="https://unsplash.com/@georgeb2?utm_source=unsplash&utm_medium=referral&utm_content=creditCopyText">George Berberich</a> on <a href="https://unsplash.com/photos/green-leafed-tree-AXcjq7E01EE?utm_source=unsplash&utm_medium=referral&utm_content=creditCopyText">Unsplash</a></p>
</footer>

<style>
    .match-list { list-style: none; margin: 0 0 0.75rem; padding: 0; display: grid; gap: 0.4rem; }
    .match-row {
        display: flex; align-items: center; justify-content: space-between; gap: 1rem;
        padding: 0.6rem 0.9rem; border-radius: 0.25rem; text-decoration: none; color: inherit;
        background: var(--bg-card); border: 1px solid var(--border-color);
    }
    a.match-row[href]:hover { border-color: var(--color-brand-500); }
    .match-main { display: flex; flex-direction: column; min-width: 0; }
    .match-name { font-weight: 600; }
    .match-owner { font-size: 0.85rem; color: var(--text-muted); }
    .match-grade { font-size: 1rem; min-width: 44px; flex-shrink: 0; }
    .match-ungraded { font-size: 0.8rem; color: var(--text-muted); flex-shrink: 0; }
    .brand-showcase { margin-bottom: 2rem; }
    .showcase-sub { margin: -0.25rem 0 1rem; opacity: 0.8; }
    .showcase-row { display: flex; align-items: flex-start; gap: 0.75rem; margin-bottom: 0.75rem; }
    .showcase-letter { flex: 0 0 auto; min-width: 2.5rem; width: 2.5rem; text-align: center; }
    .showcase-sub a { color: var(--color-brand-500); }
    .showcase-brands { list-style: none; margin: 0; padding: 0; display: flex; flex-wrap: wrap; gap: 0.5rem; }
    .brand-chip { display: flex; flex-direction: column; padding: 0.35rem 0.7rem; border: 1px solid rgba(148, 163, 184, 0.35); border-radius: 0.5rem; text-decoration: none; color: inherit; line-height: 1.2; }
    .brand-chip:hover { border-color: var(--color-brand-500); }
    .chip-brand { font-weight: 600; }
    .chip-owner { font-size: 0.75rem; opacity: 0.65; }
    .card-brands { font-size: 0.85rem; margin: 0.4rem 0; }
    .card-brands-label { font-weight: 600; }
    .card-brands-more { opacity: 0.65; }
</style>

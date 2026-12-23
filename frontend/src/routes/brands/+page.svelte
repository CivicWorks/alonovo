<script lang="ts">
    import { base } from '$app/paths';
    import { onMount } from 'svelte';
    import { fetchBrands, fetchCompanies, fetchValues } from '$lib/api';
    import { computeOverallGrade, getGradeClass } from '$lib/utils';
    import type { BrandMapping } from '$lib/types';

    let brands: BrandMapping[] = $state([]);
    let gradeByName: Record<string, string | null> = $state({});
    let linkByName: Record<string, string | number> = $state({});
    let loading = $state(true);
    let error = $state('');
    let query = $state('');

    onMount(async () => {
        try {
            const [cs, values, b] = await Promise.all([fetchCompanies(), fetchValues(), fetchBrands()]);
            const g: Record<string, string | null> = {};
            const t: Record<string, string | number> = {};
            for (const c of cs) {
                g[c.name] = computeOverallGrade(c, values);
                t[c.name] = c.ticker || c.id;
            }
            gradeByName = g;
            linkByName = t;
            brands = b;
        } catch (e) {
            error = e instanceof Error ? e.message : 'Failed to load';
        } finally {
            loading = false;
        }
    });

    // One row per brand and owner, A to Z
    let rows = $derived(
        brands
            .filter(b => !query.trim() || `${b.brand_name} ${b.company_name}`.toLowerCase().includes(query.trim().toLowerCase()))
            .sort((a, b) => a.brand_name.localeCompare(b.brand_name) || a.company_name.localeCompare(b.company_name))
    );

    let letters = $derived([...new Set(rows.map(r => firstLetter(r.brand_name)))]);

    function firstLetter(s: string): string {
        const c = s.normalize('NFD').charAt(0).toUpperCase();
        return /[A-Z]/.test(c) ? c : '#';
    }
</script>

<svelte:head>
    <title>Brands and who makes them — Shopping For A Better World</title>
</svelte:head>

<div class="brands-page">
    <a href="{base}/" class="back-btn">&larr; Back to companies</a>

    <h1>Brands A to Z</h1>
    <p class="subtitle">Brands sold in the United States, the company that owns each one, and that company's overall grade.</p>

    <p class="country-note"><strong>Brand names vary by country.</strong> This list is for the US. The same brand
        can belong to a different company in another country (for example, Cheerios is made by General Mills
        in the US but by Nestlé in most other countries), and a product may be sold under a different name abroad.
        Owners also change when brands are bought and sold, so check the company page for the latest.</p>

    {#if loading}
        <p>Loading&hellip;</p>
    {:else if error}
        <p class="error">{error}</p>
    {:else}
        <input class="filter" type="text" placeholder="Find a brand or company..." bind:value={query} />
        <p class="count"><strong>{rows.length}</strong> brands</p>
        <nav class="letters">{#each letters as l}<a href="#letter-{l}">{l}</a>{/each}</nav>

        <table class="brand-table">
            <thead>
                <tr><th>Brand</th><th>Company</th><th>Grade</th></tr>
            </thead>
            <tbody>
                {#each rows as b, i}
                    {#if i === 0 || firstLetter(rows[i - 1].brand_name) !== firstLetter(b.brand_name)}
                        <tr class="letter-row" id="letter-{firstLetter(b.brand_name)}"><td colspan="3">{firstLetter(b.brand_name)}</td></tr>
                    {/if}
                    <tr>
                        <td>{b.brand_name}{#if b.role && b.role !== 'brand owner'}<span class="role"> · {b.role}</span>{/if}</td>
                        <td>{#if linkByName[b.company_name]}<a href="{base}/company/{linkByName[b.company_name]}">{b.company_name}</a>{:else}{b.company_name}{/if}</td>
                        <td>{#if gradeByName[b.company_name]}<span class="grade-badge {getGradeClass(gradeByName[b.company_name] || '')}">{gradeByName[b.company_name]}</span>{:else}<span class="ungraded">Not graded yet</span>{/if}</td>
                    </tr>
                {/each}
            </tbody>
        </table>
    {/if}
</div>

<style>
    .brands-page { max-width: 900px; margin: 0 auto; padding: 1rem 0 3rem; }
    .subtitle { color: var(--muted, #94a3b8); max-width: 42rem; }
    .country-note { border-left: 3px solid #f59e0b; padding: 0.6rem 0.9rem; background: rgba(245, 158, 11, 0.08); max-width: 46rem; }
    .filter { box-sizing: border-box; width: 100%; max-width: 24rem; padding: 0.5rem 0.7rem; margin-top: 1rem; }
    .count { margin: 1rem 0 0.5rem; }
    .letters { display: flex; flex-wrap: wrap; gap: 0.4rem; margin-bottom: 0.75rem; }
    .back-btn, .letters a, .brand-table a { color: var(--accent); }
    .letters a { text-decoration: none; font-weight: 600; }
    .brand-table { width: 100%; border-collapse: collapse; }
    .brand-table th { text-align: left; font-size: 0.8rem; text-transform: uppercase; letter-spacing: 0.05em; opacity: 0.7; padding: 0.4rem 0.6rem; }
    .brand-table td { padding: 0.45rem 0.6rem; border-top: 1px solid rgba(148, 163, 184, 0.2); }
    .letter-row td { font-weight: 700; font-size: 1.1rem; padding-top: 1rem; }
    .role { opacity: 0.65; font-size: 0.85rem; }
    .ungraded { opacity: 0.6; font-size: 0.85rem; }
    .brand-table a { text-decoration: none; }
    .brand-table a:hover { text-decoration: underline; }
    .error { color: #ef4444; }
</style>

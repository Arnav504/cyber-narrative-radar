"""Tests for lightweight TF-IDF + KMeans narrative clustering."""

import re

from app.analytics.clustering import ClusterPost, cluster_posts
from app.analytics.html_text import to_plain_text

_HTML_TAG_TOKENS = {"td", "li", "div", "nbsp", "ul", "table", "span", "href", "br"}


def _tokens(value: str) -> set[str]:
    return {part for part in re.split(r"[^a-z0-9]+", value.lower()) if part}


def test_cluster_posts_returns_id_label_count_and_posts() -> None:
    posts = [
        ("p1", "Ransomware lockbit encrypts logistics systems and demands payment"),
        ("p2", "Ransomware gang lockbit hits another logistics vendor with ransom"),
        ("p3", "Phishing campaign targets bank staff with fake login MFA reset"),
        ("p4", "Spear phishing emails harvest credentials through fake login pages"),
        ("p5", "Zero-day critical vulnerability CVE exploit in cloud gateway"),
        ("p6", "Critical vulnerability and zero-day exploit disclosed for cloud"),
    ]

    clusters = cluster_posts(posts, n_clusters=3, top_terms=3)

    assert len(clusters) == 3
    for cluster in clusters:
        assert isinstance(cluster.cluster_id, int)
        assert isinstance(cluster.label, str) and cluster.label
        assert cluster.count == len(cluster.posts)
        assert cluster.count >= 1
        assert all(isinstance(post, ClusterPost) for post in cluster.posts)
        assert len(cluster.top_terms) > 0
        # Label is derived from top TF-IDF terms for explainability.
        assert cluster.label == " / ".join(cluster.top_terms)

    assigned_ids = {post.id for cluster in clusters for post in cluster.posts}
    assert assigned_ids == {"p1", "p2", "p3", "p4", "p5", "p6"}


def test_cluster_posts_is_deterministic() -> None:
    posts = [
        ClusterPost(id="a", text="Data breach exposes customer records and leaked data"),
        ClusterPost(id="b", text="Customer data breach leaked records from retailer"),
        ClusterPost(id="c", text="Phishing social engineering credential harvesting campaign"),
        ClusterPost(id="d", text="Business email compromise phishing and fake login"),
    ]

    first = cluster_posts(posts, n_clusters=2, random_state=42)
    second = cluster_posts(posts, n_clusters=2, random_state=42)

    assert [(c.cluster_id, c.label, c.count) for c in first] == [
        (c.cluster_id, c.label, c.count) for c in second
    ]


def test_cluster_posts_handles_empty_input() -> None:
    assert cluster_posts([]) == []
    assert cluster_posts([("x", "   ")]) == []
    assert cluster_posts([("x", "<div><ul><li>&nbsp;</li></ul></div>")]) == []


def test_to_plain_text_strips_tags_and_entities() -> None:
    raw = (
        "<div class=\"OutlineElement\"><p>Hello&nbsp;"
        "<a href='https://example.com'>world</a></p><ul><li>item</li></ul></div>"
    )
    assert to_plain_text(raw) == "Hello world item"
    assert to_plain_text("<script>td li div</script><p>ransomware</p>") == "ransomware"
    assert to_plain_text("Already plain text") == "Already plain text"


def test_cluster_labels_ignore_html_tag_names() -> None:
    posts = [
        (
            "p1",
            "<div class='OutlineElement'><p>Ransomware lockbit encrypts logistics"
            "&nbsp;systems</p><ul><li>payment demand</li></ul></div>",
        ),
        (
            "p2",
            "<table><tr><td>Ransomware</td><td>lockbit</td><td>encrypts</td>"
            "<td>logistics</td><td>systems</td></tr></table>",
        ),
        (
            "p3",
            "<div><p>Phishing campaign targets bank staff with fake login "
            "MFA reset</p></div>",
        ),
        (
            "p4",
            "<ul><li>Spear phishing emails harvest credentials through "
            "fake login pages</li></ul>",
        ),
        (
            "p5",
            "<div>Zero-day critical vulnerability CVE exploit in cloud gateway</div>",
        ),
        (
            "p6",
            "<p>Critical vulnerability and zero-day exploit disclosed for cloud</p>",
        ),
    ]

    clusters = cluster_posts(posts, n_clusters=3, top_terms=3)

    assert clusters
    meaningful = {"ransomware", "phishing", "vulnerability", "lockbit", "exploit", "login"}
    seen: set[str] = set()
    for cluster in clusters:
        tokens = _tokens(cluster.label)
        for term in cluster.top_terms:
            tokens |= _tokens(term)
        assert tokens.isdisjoint(_HTML_TAG_TOKENS)
        seen |= tokens

    assert seen & meaningful

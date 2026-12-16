<?xml version="1.0" encoding="UTF-8"?>
<xsl:stylesheet version="1.0" xmlns:xsl="http://www.w3.org/1999/XSL/Transform">
<xsl:output method="html" encoding="UTF-8" indent="no"/>
<xsl:template match="/">
<html lang="en"><head><meta charset="utf-8"/><meta name="viewport" content="width=device-width,initial-scale=1"/><meta name="robots" content="noindex"/>
<title>The Bay View Bulletin feed</title><link rel="stylesheet" href="/assets/v2.css"/></head>
<body><main class="wrap" style="max-width:760px;padding-top:24px">
<p style="margin:0 0 6px"><a href="/" style="color:var(--lake);font-weight:600">The Bay View Bulletin</a></p>
<h1 class="pagehead">This is our news feed</h1>
<div class="askbox"><p>A feed lets a feed reader app show every new Bulletin story as it&#8217;s published. To follow the Bulletin this way, copy this page&#8217;s address, <b>bayviewbulletin.com/feed.xml</b>, into a feed reader such as Feedly, Inoreader or NetNewsWire.</p>
<p>Just want today&#8217;s news? <a href="/">Go to the front page</a>.</p></div>
<h2 class="kicker" style="margin:22px 0 6px">Latest stories</h2>
<div class="list"><xsl:for-each select="rss/channel/item"><a href="{link}"><span class="kicker"><xsl:value-of select="category"/> · <xsl:value-of select="substring(pubDate,1,16)"/></span><h3><xsl:value-of select="title"/></h3><p><xsl:value-of select="description"/></p></a></xsl:for-each></div>
</main></body></html>
</xsl:template>
</xsl:stylesheet>

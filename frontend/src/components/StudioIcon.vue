<script setup>
// Lucide icons (ISC licence), imported individually so the bundle only carries what the shell uses.
import {
	ArrowRight,
	Check,
	ChevronDown,
	CircleAlert,
	Database,
	ExternalLink,
	Eye,
	FileText,
	Globe,
	History,
	Image,
	Info,
	Layers,
	LayoutDashboard,
	LayoutGrid,
	Lock,
	LogOut,
	Menu,
	Palette,
	PanelLeftClose,
	PanelLeftOpen,
	PanelsTopLeft,
	Play,
	Plug,
	Plus,
	RotateCcw,
	ShieldCheck,
	Sparkles,
	TriangleAlert,
	X,
} from "lucide-vue-next";

const ICONS = {
	ArrowRight,
	Check,
	ChevronDown,
	CircleAlert,
	Database,
	ExternalLink,
	Eye,
	FileText,
	Globe,
	History,
	Image,
	Info,
	Layers,
	LayoutDashboard,
	LayoutGrid,
	Lock,
	LogOut,
	Menu,
	Palette,
	PanelLeftClose,
	PanelLeftOpen,
	PanelsTopLeft,
	Play,
	Plug,
	Plus,
	RotateCcw,
	ShieldCheck,
	Sparkles,
	TriangleAlert,
	X,
};

const props = defineProps({
	name: { type: String, required: true },
	size: { type: Number, default: 18 },
	strokeWidth: { type: Number, default: 1.8 },
});
</script>

<template>
	<component
		:is="ICONS[props.name] || Info"
		:size="props.size"
		:stroke-width="props.strokeWidth"
		aria-hidden="true"
		focusable="false"
		class="stu-icon"
	/>
</template>
